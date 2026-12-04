BEGIN;
CREATE TABLE users.account_roles (
    user_id BIGINT NOT NULL REFERENCES users.users(id),
    role VARCHAR(20) NOT NULL CHECK (role IN ('STUDENT','PROFESSOR','ADMIN')),
    PRIMARY KEY (user_id, role)
);
INSERT INTO users.account_roles SELECT id, role FROM users.users;
ALTER TABLE users.users DROP COLUMN role;
ALTER TABLE users.users ALTER COLUMN email DROP NOT NULL;
CREATE UNIQUE INDEX users_email_case_insensitive ON users.users (lower(email)) WHERE email IS NOT NULL;
ALTER TABLE users.users ADD COLUMN anonymized BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users.users ADD COLUMN auth_version BIGINT NOT NULL DEFAULT 0;
COMMIT;
