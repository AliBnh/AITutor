# Phase 1 foundation

The repository uses Java 21, Maven 3.9.9, Node 22.13.1, Docker Compose and Python 3.11. The web app uses lockfile-pinned dependencies. Auth endpoints are described in `contracts/auth.openapi.yaml`.

## Develop and verify

- Run `mvn --batch-mode verify` for the JVM build and unit tests.
- Run `npm ci --prefix apps/web`, then `npm --prefix apps/web run lint`, `npm --prefix apps/web run format:check`, and `npm --prefix apps/web run build`.
- Install `scripts/phase1-test-requirements.txt` and the Chromium, Firefox and WebKit Playwright engines. Run `python -B scripts/phase1_acceptance.py --browser`. The harness allocates its own PostgreSQL and Redis project, generates test credentials, uses loopback endpoints and removes only its own containers and volumes.
- From the repository root, `node apps/web/node_modules/husky/bin.js` installs local Git hooks after dependencies are installed. The hooks check lint, formatting, types and Conventional Commits.
- For a new development stack, populate an ignored `.env.dev` using `.env.dev.example`. Use distinct random values of at least 32 bytes for the JWT and internal keys. `make dev` starts the application stack, and `make migrate` applies pending Flyway migrations. If reusing already-initialized data volumes, keep their current database and object-store credentials until they are deliberately rotated.
- The first Admin is created with the user-service jar and arguments `--spring.main.web-application-type=none --aitutor.bootstrap=true`. Supply `AITUTOR_BOOTSTRAP_EMAIL` and `AITUTOR_BOOTSTRAP_PASSWORD` as process environment secrets, along with the normal service connection settings. The command serializes first-admin creation and rejects a second bootstrap.

## Contracts and operational boundaries

| Action | Required authority |
|---|---|
| Register | Public, with rate limiting. Creates one Student grant. |
| Log in | Public, with rate limiting and an active account. |
| Refresh or log out | Refresh cookie and matching browser Origin. Refresh requires an active account. |
| Read or anonymize an account | Authenticated owner. An active Admin successor is required before the last available Admin can anonymize. |
| Create privileged accounts, grant roles or suspend accounts | Explicit Admin grant. |
| Manage learning material | Explicit Professor grant. Implemented in the content phases. |

- PostgreSQL owns account state and role grants. Migration V7 preserves existing single-role assignments. The user service uses one account row, role grants and profile tables. JDBC transactions keep role and audit changes explicit.
- The gateway rejects unauthenticated requests and checks current account state through a service-authenticated route. The user service also checks authorization before protected operations. Redis rotates opaque refresh tokens atomically. Replay invalidates the refresh family. Suspension and role changes revoke existing access and refresh credentials through the account authentication version.
- The access token stays in browser memory. The refresh cookie is HttpOnly, same-site strict and Secure in production. Browser cookie operations require the configured Origin. The PWA caches the shell and static assets. API responses use the live gateway.
- The gateway forwards a W3C trace context and returns an opaque request ID. The proxy leaves API request logs disabled. The Phase 1 privacy service provides keyed pseudonyms and a restricted math-only inference sanitizer. External AI calls and inference payload wiring belong to their later service phases.
- The web router uses React Router 7 so the build can consume security fixes. Endpoints concerning curriculum, practice, grading and recommendations belong to their later phases.
- Once the GitHub remote exists, require the Phase 1 workflow and one approving PR review on `main` and `develop`. CI configuration and local hooks are included in the repository.

## Local acceptance evidence · 2026-12-04

| Step | Verified result |
|---|---|
| Contracts and foundation | The OpenAPI document loaded with eight paths. A clean snapshot of Git-eligible files built the Maven reactor and the lockfile-based frontend. Disposable PostgreSQL applied migrations V1–V7 and preserved an existing V6 Professor grant. |
| Accounts and sessions | JVM unit tests and HTTP acceptance passed. Coverage included student-only registration, duplicate accounts, JWT expiry/signatures, simultaneous refresh and replay, suspension, role changes, logout, anonymization and first-Admin bootstrap. |
| Gateway | Verified exact-origin CORS, request IDs, anonymous throttling, current suspension enforcement and fail-closed reads with Redis and PostgreSQL outages. The isolated Java 21/Nginx Compose run served the web build and proxied registration, protected reads and cookie rotation. |
| Web | Type checking, lint, formatting and the production build passed. Chromium, Firefox and WebKit verified the French auth flow, refresh on reload, logout, offline status and layout at 320 and 1920 pixels. The production npm audit reported zero known vulnerabilities. |
| Final acceptance | Four JVM unit tests and the Phase 1 acceptance suites passed. The Phase 0 regression suite also passed all 133 tests with migration V7 applied. The five isolated Phase 1 containers consumed about 509 MiB total during the post-smoke sample on the target laptop. This is a point measurement, not a load benchmark. |

Hosted GitHub execution and branch protection are pending the remote repository. The local acceptance projects were removed and the existing Docker containers were left running.
