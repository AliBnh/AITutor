package org.aitutor.users;

import java.util.*;
import org.aitutor.auth.Tokens;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class Accounts {
    record Account(long internalId, UUID id, String email, String hash, String firstName, String lastName,
                   boolean suspended, boolean anonymized, long version, List<String> roles) {
        PublicUser view() { return new PublicUser(id, firstName, lastName, roles); }
    }
    record PublicUser(UUID id, String firstName, String lastName, List<String> roles) {}
    private static final Set<String> ROLES = Set.of("ADMIN", "PROFESSOR", "STUDENT");
    private static final String SELECT = """
        SELECT u.id, u.public_id, u.email, u.password_hash, u.first_name, u.last_name, u.suspended,
               u.anonymized, u.auth_version, ARRAY(SELECT r.role FROM users.account_roles r
                  WHERE r.user_id=u.id ORDER BY r.role) AS roles FROM users.users u WHERE
        """;
    private final JdbcTemplate db;
    private final PasswordEncoder passwords;
    private final RefreshStore sessions;
    private final String dummyHash;
    Accounts(JdbcTemplate db, PasswordEncoder passwords, RefreshStore sessions) {
        this.db = db; this.passwords = passwords; this.sessions = sessions;
        this.dummyHash = passwords.encode(UUID.randomUUID().toString());
    }
    private Account find(String predicate, Object id) {
        return db.query(SELECT + predicate, (r, i) -> new Account(r.getLong("id"),
            r.getObject("public_id", UUID.class), r.getString("email"), r.getString("password_hash"),
            r.getString("first_name"), r.getString("last_name"), r.getBoolean("suspended"),
            r.getBoolean("anonymized"), r.getLong("auth_version"),
            List.of((String[]) r.getArray("roles").getArray())), id).stream().findFirst().orElse(null);
    }
    @Transactional
    public Account create(String email, String password, String first, String last, Set<String> roles) {
        validateRoles(roles);
        validatePassword(password);
        UUID id;
        try {
            id = db.queryForObject("""
                INSERT INTO users.users (email,password_hash,first_name,last_name)
                VALUES (?,?,?,?) RETURNING public_id
                """, UUID.class, normalize(email), passwords.encode(password), first.strip(), last.strip());
        } catch (DuplicateKeyException ex) { throw error(HttpStatus.CONFLICT, "account_exists"); }
        Account account = find("u.public_id=?", id);
        writeRoles(account.internalId(), roles);
        return find("u.public_id=?", id);
    }
    Account login(String email, String password) {
        if (password.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 72)
            throw error(HttpStatus.UNAUTHORIZED, "invalid_credentials");
        Account account = find("lower(u.email)=?", normalize(email));
        if (!passwords.matches(password, account == null ? dummyHash : account.hash()) || account == null || account.anonymized())
            throw error(HttpStatus.UNAUTHORIZED, "invalid_credentials");
        return active(account);
    }
    Account authorize(Tokens.Identity identity) {
        if (identity == null) throw error(HttpStatus.UNAUTHORIZED, "invalid_token");
        Account account = find("u.public_id=?", identity.id());
        if (account == null || account.anonymized()) throw error(HttpStatus.UNAUTHORIZED, "invalid_token");
        active(account);
        if (account.version() != identity.authVersion()) throw error(HttpStatus.UNAUTHORIZED, "revoked_token");
        return account;
    }
    private Account active(Account account) {
        if (account.suspended() || sessions.suspended(account.id(), account.version()))
            throw error(HttpStatus.FORBIDDEN, "suspended");
        return account;
    }
    Account admin(Tokens.Identity identity) {
        Account account = authorize(identity);
        if (!account.roles().contains("ADMIN")) throw error(HttpStatus.FORBIDDEN, "role_denied");
        return account;
    }
    @Transactional
    public void changeRoles(Account actor, UUID id, Set<String> roles) {
        validateRoles(roles);
        verifyAdministrativeMutation(actor);
        if (actor.id().equals(id)) throw error(HttpStatus.CONFLICT, "self_mutation");
        Account target = lockTarget(id);
        db.update("DELETE FROM users.account_roles WHERE user_id=?", target.internalId());
        writeRoles(target.internalId(), roles);
        db.update("UPDATE users.users SET auth_version=auth_version+1, updated_at=now() WHERE id=?", target.internalId());
    }
    @Transactional
    public void suspend(Account actor, UUID id, boolean value, String reason) {
        verifyAdministrativeMutation(actor);
        if (actor.id().equals(id)) throw error(HttpStatus.CONFLICT, "self_mutation");
        Account target = lockTarget(id);
        boolean changed = target.suspended() != value;
        if (changed) {
            db.update("UPDATE users.users SET suspended=?, auth_version=auth_version+1, updated_at=now() WHERE id=?", value, target.internalId());
            db.update("INSERT INTO users.suspension_actions(target_user_id,admin_user_id,action,reason) VALUES (?,?,?,?)",
                target.internalId(), actor.internalId(), value ? "SUSPEND" : "UNSUSPEND", reason.strip());
        }
        long version = target.version() + (changed ? 1 : 0);
        org.springframework.transaction.support.TransactionSynchronizationManager.registerSynchronization(
            new org.springframework.transaction.support.TransactionSynchronization() {
                @Override public void afterCommit() { sessions.recordSuspension(id, version, value); }
            });
    }
    @Transactional
    public void anonymize(Account account) {
        if (account.roles().contains("ADMIN")) {
            verifyAdministrativeMutation(account);
            boolean replacement = Boolean.TRUE.equals(db.queryForObject("""
                SELECT EXISTS (SELECT 1 FROM users.account_roles r JOIN users.users u ON u.id=r.user_id
                  WHERE r.role='ADMIN' AND u.id<>? AND NOT u.suspended AND NOT u.anonymized)
                """, Boolean.class, account.internalId()));
            if (!replacement) throw error(HttpStatus.CONFLICT, "admin_deletion_requires_transfer");
        }
        db.update("""
            UPDATE users.users SET email=NULL, first_name=NULL, last_name=NULL, anonymized=TRUE,
              password_hash=?, auth_version=auth_version+1, updated_at=now() WHERE id=?
            """, dummyHash, account.internalId());
        db.update("UPDATE users.professor_profiles SET academic_specialty=NULL,institution_name=NULL WHERE user_id=?", account.internalId());
    }
    private Account lockTarget(UUID id) {
        Account target = find("u.public_id=? AND NOT u.anonymized FOR UPDATE OF u", id);
        if (target == null) throw error(HttpStatus.NOT_FOUND, "account_unavailable");
        return target;
    }
    private void verifyAdministrativeMutation(Account actor) {
        db.execute("SELECT pg_advisory_xact_lock(450112653)");
        admin(new Tokens.Identity(actor.id(), actor.version()));
    }
    private void writeRoles(long id, Set<String> roles) {
        for (String role : roles) db.update("INSERT INTO users.account_roles VALUES (?,?)", id, role);
        if (roles.contains("STUDENT")) db.update("INSERT INTO users.student_profiles(user_id) VALUES (?) ON CONFLICT DO NOTHING", id);
        if (roles.contains("PROFESSOR")) db.update("INSERT INTO users.professor_profiles(user_id) VALUES (?) ON CONFLICT DO NOTHING", id);
    }
    private static String normalize(String email) { return email.strip().toLowerCase(Locale.ROOT); }
    static void validatePassword(String value) {
        if (value.length() < 12 || value.indexOf(0) >= 0 || value.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 72)
            throw error(HttpStatus.UNPROCESSABLE_ENTITY, "password_length");
    }
    private static void validateRoles(Set<String> roles) {
        if (roles == null || roles.isEmpty() || !ROLES.containsAll(roles))
            throw error(HttpStatus.UNPROCESSABLE_ENTITY, "invalid_roles");
    }
    static ResponseStatusException error(HttpStatus status, String reason) { return new ResponseStatusException(status, reason); }
}
