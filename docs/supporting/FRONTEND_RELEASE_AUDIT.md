# AITutor frontend release audit

## Release inventory

| Phase | Scope | Evidence and release status at the audit baseline |
| --- | --- | --- |
| 0 | Acquisition, normalization and curated content | Recorded exit gate passed 41 checks. The eligible catalogue has 15 reviewed chapter summaries and 150 exercises. Paid resources were excluded. Released on `main`. |
| 1 | Foundation, authentication and role enforcement | Merged on `main`, with browser coverage and Redis/PostgreSQL fail-closed checks. |
| 2 | Versioned catalogue, publication and retrieval | Merged on `main` at `859935b`. The retrieval fix is included. The chapter benchmark measures recall at five against 15 curated queries. |
| 3 | Exercise workspace, progressive hints and tutoring | PR #4 passed hosted acceptance at `8555bd2`. Local Docker runs the workspace. GitHub requires an independent approving review to merge. This frontend branch builds on that PR. |
| 4 | Grading and feedback | The durable submission intake is present. Grading dispatch, scoring, feedback, clarification and review are still outstanding. |
| 5 | Mastery and recommendations | Individual mastery tracking, study history and adaptive recommendation UI are outstanding. |
| 6 | Administration | Backend account mutations and Professor content writes exist. The rebuild adds a management screen for these endpoints. A scalable searchable account and draft catalogue needs backend listing contracts. |
| 7 | Release hardening | Production deployment, load validation, operations and the full security/accessibility release gate are outstanding. |

## Frontend and backend coverage

| Workflow | Backend and permissions | Frontend and expected outcomes | Verification |
| --- | --- | --- | --- |
| Landing | Public | Explains BIOF curriculum and shows one worked factorization with links to sign in or register. | Browser visual review |
| Authentication | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Validated forms, session restoration, protected navigation, offline notice and authentication error messages. | Three-engine browser suite and API acceptance |
| Profile and anonymization | `GET/DELETE /users/me`, authenticated owner | Name comes from the verified session. The privacy panel requires explicit confirmation before anonymization. | API acceptance and browser account coverage |
| Curriculum | `/curriculum/chapters` and chapter skills, authenticated | Search over loaded chapter and skill names, expandable chapters and optional out-of-program visibility. | Isolated catalogue checks and browser navigation |
| Learning content | Skill summary and prerequisite endpoints, authenticated | Math-rendered concepts, theorems, examples and accessible graph text. | Isolated API and browser |
| Exercises | Eligible list, detail and rubric, authenticated | Skill/difficulty filters, pagination, safe public exercise and rubric. | Catalogue and browser |
| Practice and tutor | Submission, surrender, worked solution, hints and concept routes, Student | Ordered working, KaTeX preview, three hints, solution reveal and concept support. | Isolated acceptance plus earlier live Groq validation |
| Account management | Create, role change and suspension endpoints, Admin | Masked password for account creation, explicit UUID for existing account mutations, status and conflict feedback. | Existing API acceptance and role-gated browser screen |
| Curriculum management | Chapter create, skill edit, summary upsert and prerequisite add/remove, Professor | Version-aware forms with JSON for structured payloads and explicit confirmation for removals. | Existing API acceptance and role-gated browser screen |
| Exercise management | Exercise create/revision, rubric updates and withdrawal, Professor | Structured payloads, UUID/revision input, publication status response and withdrawal confirmation. | Existing API acceptance and role-gated browser screen |

Streaming chat, conversation history, billing, uploads and notifications have no released backend contract. They are absent from navigation. Administrative write forms still need task-specific editors, a searchable management catalogue and individual browser-level mutation coverage. JSON authoring requires knowledge of the existing API contract. The student experience uses a single light theme.

## Design and verification

The interface uses shared CSS tokens and native controls, with React Router, React Query, React Hook Form, KaTeX and React Flow retained. Shadcn's Vite setup, Mantine's component suite and React Aria's primitives were reviewed. The implemented route and control set fit native elements, which avoid introducing a second component runtime. The visual system uses an editorial serif for titles and equations, system sans for controls, ink navy, warm paper and terracotta, a worked example on the landing page, responsive split layouts, and motion limited to control feedback with a reduced-motion override.

The original desktop/mobile captures showed broken French accents in production labels and a visually unstructured exercise workspace. The rebuild corrects the localization strings, groups the exercise and working panes, and preserves the long-expression scroll region. The web package removes unused Tailwind configuration and dependencies. Lazy-loading the prerequisite graph reduces the curriculum chunk from about 604 kB to 419 kB before compression, or 127 kB gzip.

The local browser capture pass generated 36 final screenshots at 320, 390, 768 and 1440 pixels. The landing, authentication, account, curriculum, course, prerequisite and exercise views were inspected across representative widths. The interaction check covered keyboard focus, search and its empty state, working preview, and surrender cancellation. Axe returned zero violations in the six scanned views. That automated sample does not establish conformance for the entire app. The observed local landing DOMContentLoaded was 96 ms in one Chromium navigation.

The targeted local build, TypeScript, lint, formatting, production dependency audit and isolated acceptance suite passed. The full npm audit also reported 11 low or moderate development dependency findings. The running development Redis, Kafka, Qdrant and MinIO containers use older all-interface port bindings. The checked-in Compose file uses loopback. Qdrant still reports a client/server compatibility warning.

## Reproduction

```powershell
npm.cmd --prefix apps/web ci
npm.cmd --prefix apps/web run lint
npm.cmd --prefix apps/web run format:check
npm.cmd --prefix apps/web run build
npm.cmd --prefix apps/web audit --omit=dev --audit-level=high
mvn.cmd verify
python -m pip install -r scripts/phase1-test-requirements.txt -r apps/phase2/requirements.txt -r apps/phase2/practice-requirements.txt
python -m playwright install chromium firefox webkit
python -B apps/phase2/provision_models.py
python -B scripts/phase1_acceptance.py --phase2 --browser
```

For Docker development, use the base, app and Phase 2 Compose files with the local development environment described in [Phase 2](PHASE2.md) and [Phase 3](PHASE3.md). Serve the web build behind the gateway so authenticated API requests remain same-origin. Supply the Groq key only in the service launch environment.
