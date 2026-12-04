package org.aitutor.auth;

import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.*;
import java.time.Instant;
import java.util.Date;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TokensTest {
    private static final String KEY = "local-test-signing-key-at-least-32-bytes";
    private final Tokens tokens = new Tokens(KEY);
    private final UUID subject = UUID.randomUUID();

    @Test void issuesAndAuthenticatesTheIdentity() {
        var identity = new Tokens.Identity(subject, 2);
        String bearer = "Bearer " + tokens.issue(identity);
        assertEquals(identity, tokens.verify(bearer));
        assertNull(new Tokens(KEY + "-different").verify(bearer));
        assertNull(tokens.verify("Bearer broken"));
    }
    @Test void rejectsExpiredAndForeignAudience() throws Exception {
        assertNull(tokens.verify(signed("aitutor-api", Instant.now().minusSeconds(1))));
        assertNull(tokens.verify(signed("foreign-api", Instant.now().plusSeconds(600))));
    }
    private String signed(String audience, Instant expires) throws Exception {
        var jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.HS256), new JWTClaimsSet.Builder()
            .issuer("aitutor-user-service").audience(audience).subject(subject.toString())
            .issueTime(Date.from(Instant.now().minusSeconds(200))).expirationTime(Date.from(expires))
            .claim("av", 1L).build());
        jwt.sign(new MACSigner(KEY));
        return "Bearer " + jwt.serialize();
    }
}
