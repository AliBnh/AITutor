package org.aitutor.gateway;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.*;
import org.aitutor.auth.Tokens;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.gateway.filter.*;
import org.springframework.core.Ordered;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.http.*;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Component
class AccessFilter implements GlobalFilter, Ordered {
    private static final Logger LOG = LoggerFactory.getLogger(AccessFilter.class);
    private static final Set<String> COOKIE_ROUTES = Set.of("/api/v1/auth/refresh","/api/v1/auth/logout");
    private static final Set<String> PUBLIC = Set.of("/api/v1/auth/register","/api/v1/auth/login");
    private static final RedisScript<Long> LIMIT = RedisScript.of("""
        local now = redis.call('TIME')
        local ms = now[1] * 1000 + math.floor(now[2]/1000)
        local cap = tonumber(ARGV[1])
        local last = tonumber(redis.call('HGET', KEYS[1], 'time')) or ms
        local remaining = tonumber(redis.call('HGET', KEYS[1], 'balance')) or cap
        remaining = math.min(cap, remaining + math.max(0, ms-last)*cap/60000)
        local result = 0
        if remaining >= 1 then remaining=remaining-1; result=1 end
        redis.call('HSET', KEYS[1], 'time', tostring(ms), 'balance', tostring(remaining))
        redis.call('PEXPIRE', KEYS[1], 120000)
        return result
        """, Long.class);
    private final Tokens tokens;
    private final ReactiveStringRedisTemplate redis;
    private final WebClient user;
    private final String key;
    private final List<String> origins;
    private final boolean trustEdgeAddress;
    AccessFilter(Tokens tokens, ReactiveStringRedisTemplate redis, WebClient user,
                 @Value("${AITUTOR_INTERNAL_KEY}") String key, @Value("${AITUTOR_WEB_ORIGIN}") String origin,
                 @Value("${AITUTOR_TRUST_EDGE_ADDRESS:false}") boolean trustEdgeAddress) {
        this.tokens=tokens; this.redis=redis; this.user=user; this.key=key;
        this.origins=Arrays.stream(origin.split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList();
        this.trustEdgeAddress=trustEdgeAddress;
    }
    @Override public int getOrder() { return -20; }
    @Override public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        var request = exchange.getRequest();
        String path = request.getPath().pathWithinApplication().value();
        boolean post = request.getMethod() == HttpMethod.POST;
        boolean open = post && (PUBLIC.contains(path) || COOKIE_ROUTES.contains(path));
        String authorization = request.getHeaders().getFirst(HttpHeaders.AUTHORIZATION);
        Tokens.Identity identity = open ? null : tokens.verify(authorization);
        var address = request.getRemoteAddress();
        String ip = address == null ? "unknown" : address.getAddress().getHostAddress();
        String edge = request.getHeaders().getFirst("X-AITutor-Edge-Address");
        if (trustEdgeAddress && edge != null && edge.matches("[0-9a-fA-F:.]{3,45}")) ip = edge;
        String trace = UUID.randomUUID().toString().replace("-", "");
        String span = UUID.randomUUID().toString().replace("-", "").substring(0,16);
        String traceparent = "00-" + trace + "-" + span + "-01";
        exchange.getResponse().getHeaders().set("X-Request-ID", trace);
        exchange.getResponse().beforeCommit(() -> {
            LOG.info("route=accounts method={} status={} trace_id={}",
                     request.getMethod(), exchange.getResponse().getStatusCode(), trace);
            return Mono.empty();
        });
        var next = exchange.mutate().request(request.mutate().headers(h -> {
            h.remove("X-AITutor-Internal"); h.remove("X-User-ID"); h.remove("X-User-Roles");
            h.remove("X-AITutor-Edge-Address");
            h.set("traceparent", traceparent);
        }).build()).build();
        String rateKey = identity == null ? "ip:" + ip : "user:" + identity.id();
        return redis.execute(LIMIT,List.of("gateway:limit:" + rateKey),List.of(identity == null ? "10" : "60"))
            .single().timeout(Duration.ofSeconds(2)).onErrorReturn(-1L).flatMap(allowed -> {
                if (allowed == -1L) return error(exchange,503,"dependency_unavailable");
                if (allowed == 0L) {
                    exchange.getResponse().getHeaders().set("Retry-After", identity == null ? "6" : "1");
                    return error(exchange,429,"rate_limited");
                }
                if (open) {
                    String caller = request.getHeaders().getOrigin();
                    if (caller == null ? COOKIE_ROUTES.contains(path) : !origins.contains(caller))
                        return error(exchange,403,"origin_denied");
                    return chain.filter(next);
                }
                if (identity == null) return error(exchange,401,"invalid_token");
                return user.get().uri("/internal/session").header("X-AITutor-Internal", key)
                    .header("traceparent", traceparent)
                    .header(HttpHeaders.AUTHORIZATION, authorization)
                    .exchangeToMono(r -> Mono.just(r.statusCode().value())).timeout(Duration.ofSeconds(4))
                    .onErrorReturn(503).flatMap(status -> switch (status) {
                        case 204 -> chain.filter(next);
                        case 401 -> error(exchange,401,"invalid_token");
                        case 403 -> error(exchange,403,"access_denied");
                        default -> error(exchange,503,"dependency_unavailable");
                    });
            });
    }
    private Mono<Void> error(ServerWebExchange exchange, int status, String code) {
        var response = exchange.getResponse();
        response.setStatusCode(HttpStatusCode.valueOf(status));
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        byte[] body = ("{\"error\":\"" + code + "\"}").getBytes(StandardCharsets.UTF_8);
        return response.writeWith(Mono.just(response.bufferFactory().wrap(body)));
    }
}
