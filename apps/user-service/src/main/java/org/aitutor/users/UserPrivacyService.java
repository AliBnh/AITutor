package org.aitutor.users;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.text.Normalizer;
import java.util.HexFormat;
import java.util.Optional;
import java.util.UUID;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class UserPrivacyService {
    private static final Pattern EMAIL = Pattern.compile("(?iu)[\\p{L}\\p{N}._%+-]+@[\\p{L}\\p{N}.-]+\\.[\\p{L}]{2,}");
    private static final Pattern PHONE = Pattern.compile("(?<!\\d)(?:\\+?\\d[ ()-]*){9,15}(?!\\d)");
    private static final Pattern CREDENTIAL = Pattern.compile("(?i)\\b(?:password|mot de passe|api[_ -]?key|bearer)\\b");
    private final byte[] key;
    public UserPrivacyService(@Value("${AITUTOR_INTERNAL_KEY}") String key) {
        this.key = key.getBytes(StandardCharsets.UTF_8);
    }
    public String pseudonym(UUID id) {
        try {
            var mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return HexFormat.of().formatHex(mac.doFinal(("privacy:" + id).getBytes(StandardCharsets.UTF_8)));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }
    public Optional<String> sanitizeMathForInference(String working) {
        if (working == null || working.length() > 12000) return Optional.empty();
        String text = Normalizer.normalize(working, Normalizer.Form.NFKC).strip();
        if (text.isEmpty() || CREDENTIAL.matcher(text).find()) return Optional.empty();
        text = EMAIL.matcher(text).replaceAll("[redacted]");
        text = PHONE.matcher(text).replaceAll("[redacted]");
        // Free prose and remaining identifiers need a future reviewed inference path.
        String math = text.replace("[redacted]", "");
        if (math.isBlank() || !math.matches("[0-9a-zA-ZÏ€Î¸Î»+*/=<>^_.(),;:{}| âˆ’Ã—Ã·â‰¤â‰¥âˆšâˆžÂ²Â³\\[\\]\\r\\n\\t-]+")
                || Pattern.compile("[a-zA-Z]{2,}").matcher(math).find()) return Optional.empty();
        return Optional.of(text);
    }
}
