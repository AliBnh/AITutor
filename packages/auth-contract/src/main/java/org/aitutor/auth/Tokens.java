package org.aitutor.auth;

import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.*;
import com.nimbusds.jwt.*;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.UUID;

public final class Tokens {
    public record Identity(UUID id, long authVersion) {}
    private final byte[] secret;
    public Tokens(String key) {
        this.secret = key.getBytes(StandardCharsets.UTF_8);
        if (secret.length < 32) throw new IllegalArgumentException("JWT key must be at least 32 bytes");
    }
    public String issue(Identity subject) {
        try {
            Instant now = Instant.now();
            var jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.HS256), new JWTClaimsSet.Builder()
                .issuer("aitutor-user-service").audience("aitutor-api")
                .subject(subject.id().toString()).issueTime(Date.from(now))
                .expirationTime(Date.from(now.plusSeconds(900)))
                .jwtID(UUID.randomUUID().toString()).claim("av", subject.authVersion()).build());
            jwt.sign(new MACSigner(secret));
            return jwt.serialize();
        } catch (JOSEException e) { throw new IllegalStateException(e); }
    }
    public Identity verify(String bearer) {
        if (bearer == null || !bearer.startsWith("Bearer ") || bearer.length() > 4096) return null;
        try {
            var jwt = SignedJWT.parse(bearer.substring(7));
            if (!JWSAlgorithm.HS256.equals(jwt.getHeader().getAlgorithm()) || !jwt.verify(new MACVerifier(secret))) return null;
            var claims = jwt.getJWTClaimsSet();
            Instant now = Instant.now();
            if (!"aitutor-user-service".equals(claims.getIssuer()) || !claims.getAudience().contains("aitutor-api")
                || claims.getExpirationTime() == null || !claims.getExpirationTime().toInstant().isAfter(now)
                || claims.getIssueTime() == null || claims.getIssueTime().toInstant().isAfter(now.plusSeconds(5))) return null;
            Long version = claims.getLongClaim("av");
            return version == null ? null : new Identity(UUID.fromString(claims.getSubject()), version);
        } catch (Exception e) { return null; }
    }
}
