package org.aitutor.users;

import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;

@Component
class RefreshStore {
    static final long LIFETIME = 604800;
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final DefaultRedisScript<String> ROTATE = new DefaultRedisScript<>("""
        local owner = redis.call('HGET', KEYS[1], 'owner')
        if not owner then return nil end
        if redis.call('HEXISTS', KEYS[1], 'used:' .. ARGV[1]) == 1 then
          redis.call('DEL', KEYS[1]); return nil
        end
        if redis.call('HGET', KEYS[1], 'current') ~= ARGV[1] then return nil end
        if redis.call('HLEN', KEYS[1]) >= 514 then redis.call('DEL', KEYS[1]); return nil end
        redis.call('HSET', KEYS[1], 'used:' .. ARGV[1], '1', 'current', ARGV[2])
        return owner
        """, String.class);
    private static final DefaultRedisScript<Long> CREATE = new DefaultRedisScript<>("""
        redis.call('HSET', KEYS[1], 'owner', ARGV[1], 'current', ARGV[2])
        redis.call('EXPIRE', KEYS[1], ARGV[3])
        return 1
        """, Long.class);
    private static final DefaultRedisScript<Long> REVOKE = new DefaultRedisScript<>("""
        if redis.call('HGET', KEYS[1], 'current') == ARGV[1]
          or redis.call('HEXISTS', KEYS[1], 'used:' .. ARGV[1]) == 1 then
          return redis.call('DEL', KEYS[1])
        end
        return 0
        """, Long.class);
    record Rotation(UUID id, long authVersion, String token) {}
    private final StringRedisTemplate redis;
    RefreshStore(StringRedisTemplate redis) { this.redis = redis; }
    String create(UUID id, long authVersion) {
        String family = UUID.randomUUID().toString(), secret = secret();
        redis.execute(CREATE, List.of(key(family)), id + ":" + authVersion, digest(secret), Long.toString(LIFETIME));
        return family + "." + secret;
    }
    Rotation rotate(String token) {
        String[] parts = parts(token);
        if (parts == null) return null;
        String next = secret();
        String owner = redis.execute(ROTATE, List.of(key(parts[0])), digest(parts[1]), digest(next));
        if (owner == null) return null;
        String[] identity = owner.split(":");
        return new Rotation(UUID.fromString(identity[0]), Long.parseLong(identity[1]), parts[0] + "." + next);
    }
    void revoke(String token) {
        String[] parts = parts(token);
        if (parts != null) redis.execute(REVOKE, List.of(key(parts[0])), digest(parts[1]));
    }
    boolean suspended(UUID id, long version) {
        return Long.toString(version).equals(redis.opsForValue().get("suspended:" + id));
    }
    void recordSuspension(UUID id, long version, boolean suspended) {
        redis.opsForValue().set("suspended:" + id, suspended ? Long.toString(version) : "active:" + version);
    }
    private static String key(String family) { return "refresh:" + family; }
    private static String[] parts(String token) {
        if (token == null || !token.matches("[a-f0-9-]{36}\\.[A-Za-z0-9_-]{43}")) return null;
        return token.split("\\.");
    }
    private static String secret() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }
    private static String digest(String value) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.US_ASCII))); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}
