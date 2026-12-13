package org.aitutor.gateway;

import java.time.Duration;
import java.util.List;
import org.aitutor.auth.Tokens;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.gateway.route.RouteLocator;
import org.springframework.cloud.gateway.route.builder.RouteLocatorBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import reactor.netty.http.client.HttpClient;

@SpringBootApplication
public class GatewayApplication {
    public static void main(String[] args) { SpringApplication.run(GatewayApplication.class, args); }
    @Bean Tokens tokens(@Value("${AITUTOR_JWT_KEY}") String key) { return new Tokens(key); }
    @Bean RouteLocator routes(RouteLocatorBuilder builder, @Value("${AITUTOR_USER_URL}") String user,
                              @Value("${AITUTOR_CURRICULUM_URL:http://127.0.0.1:8082}") String curriculum,
                              @Value("${AITUTOR_CONTENT_URL:http://127.0.0.1:8083}") String content,
                              @Value("${AITUTOR_PRACTICE_URL:http://127.0.0.1:8085}") String practice) {
        return builder.routes().route("accounts", route -> route
            .path("/api/v1/auth/**", "/api/v1/users/**", "/api/v1/admin/users", "/api/v1/admin/users/**")
            .filters(f -> f.circuitBreaker(c -> c.setName("accounts").setFallbackUri("forward:/gateway-fallback")))
            .uri(user))
            .route("curriculum", route -> route.path("/api/v1/curriculum/**",
                "/api/v1/admin/chapters", "/api/v1/admin/skills/**").uri(curriculum))
            .route("content", route -> route.path("/api/v1/content/**", "/api/v1/admin/exercises",
                "/api/v1/admin/exercises/**").uri(content))
            .route("practice", route -> route.path("/api/v1/submissions", "/api/v1/submissions/**",
                "/api/v1/exercises/*/hints/next", "/api/v1/tutor/concept")
                .metadata("response-timeout", 48000).uri(practice))
            .build();
    }
    @Bean WebClient accountsClient(@Value("${AITUTOR_USER_URL}") String user) {
        return WebClient.builder().baseUrl(user).clientConnector(new ReactorClientHttpConnector(
            HttpClient.create().responseTimeout(Duration.ofSeconds(3)))).build();
    }
    @Bean CorsWebFilter cors(@Value("${AITUTOR_WEB_ORIGIN}") String origin) {
        var config = new CorsConfiguration();
        config.setAllowedOrigins(java.util.Arrays.stream(origin.split(",")).map(String::trim).toList());
        config.setAllowedMethods(List.of("GET","POST","PUT","PATCH","DELETE","OPTIONS"));
        config.setAllowedHeaders(List.of("Content-Type","Authorization"));
        config.setExposedHeaders(List.of("X-Request-ID","Retry-After"));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);
        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**",config);
        return new CorsWebFilter(source);
    }
}
