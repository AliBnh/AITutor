package org.aitutor.users;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.*;
import org.aitutor.auth.Tokens;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
class AuthController {
    private static final String COOKIE = "aitutor_refresh";
    record Register(@Email @NotBlank @Size(max=255) String email, @NotBlank @Size(max=72) String password,
                    @NotBlank @Size(max=100) String firstName, @NotBlank @Size(max=100) String lastName) {}
    record Login(@Email @NotBlank @Size(max=255) String email, @NotBlank @Size(max=72) String password) {}
    record Privileged(@Email @NotBlank @Size(max=255) String email, @NotBlank @Size(max=72) String password,
                      @NotBlank @Size(max=100) String firstName, @NotBlank @Size(max=100) String lastName,
                      @NotEmpty Set<@NotBlank String> roles) {}
    record RoleChange(@NotEmpty Set<@NotBlank String> roles) {}
    record Suspension(@NotNull Boolean suspended, @NotBlank @Size(max=500) String reason) {}
    record Session(String accessToken, Accounts.PublicUser user) {}
    private final Accounts accounts;
    private final RefreshStore refresh;
    private final Tokens tokens;
    private final String origin;
    private final boolean secure;
    private final byte[] internalKey;
    AuthController(Accounts accounts, RefreshStore refresh, Tokens tokens,
                   @Value("${AITUTOR_WEB_ORIGIN}") String origin,
                   @Value("${AITUTOR_SECURE_COOKIE:true}") boolean secure,
                   @Value("${AITUTOR_INTERNAL_KEY}") String internalKey) {
        this.accounts = accounts; this.refresh = refresh; this.tokens = tokens;
        this.origin = origin; this.secure = secure;
        this.internalKey = internalKey.getBytes(StandardCharsets.UTF_8);
        if (this.internalKey.length < 32) throw new IllegalArgumentException("Internal key must be at least 32 bytes");
    }
    @PostMapping("/api/v1/auth/register")
    ResponseEntity<Session> register(@Valid @RequestBody Register body) {
        return session(HttpStatus.CREATED, accounts.create(body.email, body.password, body.firstName, body.lastName, Set.of("STUDENT")), null);
    }
    @PostMapping("/api/v1/auth/login")
    ResponseEntity<Session> login(@Valid @RequestBody Login body) {
        return session(HttpStatus.OK, accounts.login(body.email, body.password), null);
    }
    @PostMapping("/api/v1/auth/refresh")
    ResponseEntity<Session> rotate(@CookieValue(name=COOKIE, required=false) String cookie,
                                   @RequestHeader(value="Origin", required=false) String requestOrigin) {
        checkOrigin(requestOrigin);
        var rotated = refresh.rotate(cookie);
        if (rotated == null) throw Accounts.error(HttpStatus.UNAUTHORIZED, "invalid_refresh");
        try {
            var account = accounts.authorize(new Tokens.Identity(rotated.id(), rotated.authVersion()));
            return session(HttpStatus.OK, account, rotated.token());
        } catch (org.springframework.web.server.ResponseStatusException ex) {
            refresh.revoke(rotated.token());
            throw ex;
        }
    }
    @PostMapping("/api/v1/auth/logout")
    ResponseEntity<Void> logout(@CookieValue(name=COOKIE, required=false) String cookie,
                                @RequestHeader(value="Origin", required=false) String requestOrigin) {
        checkOrigin(requestOrigin);
        refresh.revoke(cookie);
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, cookie("", 0)).build();
    }
    @GetMapping("/api/v1/users/me")
    Accounts.PublicUser me(@RequestHeader(value="Authorization", required=false) String authorization) {
        return accounts.authorize(tokens.verify(authorization)).view();
    }
    @DeleteMapping("/api/v1/users/me")
    ResponseEntity<Void> delete(@RequestHeader(value="Authorization", required=false) String authorization) {
        accounts.anonymize(accounts.authorize(tokens.verify(authorization)));
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, cookie("", 0)).build();
    }
    @PostMapping("/api/v1/admin/users")
    ResponseEntity<Accounts.PublicUser> adminCreate(@RequestHeader(value="Authorization", required=false) String authorization,
                                                     @Valid @RequestBody Privileged body) {
        accounts.admin(tokens.verify(authorization));
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(accounts.create(body.email, body.password, body.firstName, body.lastName, body.roles).view());
    }
    @PutMapping("/api/v1/admin/users/{id}/roles")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void roles(@RequestHeader(value="Authorization", required=false) String authorization, @PathVariable UUID id,
               @Valid @RequestBody RoleChange body) {
        accounts.changeRoles(accounts.admin(tokens.verify(authorization)), id, body.roles);
    }
    @PutMapping("/api/v1/admin/users/{id}/suspension")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void suspend(@RequestHeader(value="Authorization", required=false) String authorization, @PathVariable UUID id,
                 @Valid @RequestBody Suspension body) {
        accounts.suspend(accounts.admin(tokens.verify(authorization)), id, body.suspended, body.reason);
    }
    @GetMapping("/internal/session")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void check(@RequestHeader(value="X-AITutor-Internal", defaultValue="") String key,
               @RequestHeader(value="Authorization", required=false) String authorization) {
        identity(key, authorization);
    }
    @GetMapping("/internal/identity")
    Accounts.PublicUser identity(@RequestHeader(value="X-AITutor-Internal", defaultValue="") String key,
                                 @RequestHeader(value="Authorization", required=false) String authorization) {
        if (!MessageDigest.isEqual(internalKey, key.getBytes(StandardCharsets.UTF_8)))
            throw Accounts.error(HttpStatus.UNAUTHORIZED, "invalid_service");
        return accounts.authorize(tokens.verify(authorization)).view();
    }
    private ResponseEntity<Session> session(HttpStatus status, Accounts.Account account, String rotated) {
        if (rotated == null) rotated = refresh.create(account.id(), account.version());
        var access = tokens.issue(new Tokens.Identity(account.id(), account.version()));
        return ResponseEntity.status(status).cacheControl(CacheControl.noStore())
            .header(HttpHeaders.SET_COOKIE, cookie(rotated, RefreshStore.LIFETIME))
            .body(new Session(access, account.view()));
    }
    private String cookie(String value, long ttl) {
        return ResponseCookie.from(COOKIE,value).httpOnly(true).secure(secure).sameSite("Strict")
            .path("/api/v1/auth").maxAge(Duration.ofSeconds(ttl)).build().toString();
    }
    private void checkOrigin(String requestOrigin) {
        if (requestOrigin == null || requestOrigin.isBlank() || java.util.Arrays.stream(origin.split(","))
                .map(String::trim).noneMatch(requestOrigin::equals))
            throw Accounts.error(HttpStatus.FORBIDDEN, "origin_denied");
    }
}
