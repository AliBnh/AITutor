package org.aitutor.users;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class UserPrivacyServiceTest {
    private final UserPrivacyService privacy = new UserPrivacyService("test-key");
    @Test void pseudonymsAreStableAndDoNotExposeTheOriginalId() {
        UUID id = UUID.randomUUID();
        assertEquals(privacy.pseudonym(id), privacy.pseudonym(id));
        assertNotEquals(privacy.pseudonym(id), privacy.pseudonym(UUID.randomUUID()));
        assertFalse(privacy.pseudonym(id).contains(id.toString()));
    }
    @Test void sanitizesOrWithholdsWorking() {
        assertEquals("x=3 [redacted]", privacy.sanitizeMathForInference("x=3 a@b.test").orElseThrow());
        assertTrue(privacy.sanitizeMathForInference("my password is secret").isEmpty());
        assertTrue(privacy.sanitizeMathForInference("Marie a trouve x=3").isEmpty());
    }
}
