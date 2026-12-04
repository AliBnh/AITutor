# Developer handoff — approved decisions, 2026-12-01

## Authority and scope

Read the cahier des charges for requirements, the workflow for implementation phases, and this file for approved contracts. The user's choices are 1B, 2A, 3A, unchanged professor review, 5A–12A, 13B, 14A. Only suspension and exercise provenance/authorship changes are authorized in the class diagram. Other diagrams remain frozen; see AUDIT.md for differences. main.pdf is historical.

## Domain contracts

### Cycle-aware skills (approved option 1B)

Preserve Skill.requires multiplicities, including at least one dependent per skill. Store directed edges as (skill_id, prerequisite_skill_id), uniquely. Validate references and final graph constraints transactionally; stage incomplete imports before activation. Build strongly connected components (SCCs), then the acyclic graph between components. Use visited sets for every traversal.

Foundational practice is available for every in-program skill regardless of mastery. For an advanced exercise, collect all linked skills and their components. Require mastery >= 0.6 for each prerequisite skill outside the target skill's component. Internal SCC edges do not block entry; present them as co-practice dependencies. Apply the same rule when recommending exercises. A missing progress row has mastery 0. Distinguish component accessibility from individual skill mastery. A three-skill cycle must permit foundational practice without pre-existing mastery. Cross-component prerequisites still constrain advanced practice. Do not delete dependency edges to make the graph acyclic.

### Accounts and permissions

Public registration creates Students only. Admin creates privileged accounts using authenticated authorization. Bootstrap the first Admin through a controlled deployment command, not a public registration flag. Students access only their own working, progress and feedback. Professors manage curriculum, exercise content, scoring criteria and the existing flagged-review capability. Admins manage accounts, roles and track configuration; Admin does not automatically imply Professor permissions. A person requiring both capabilities must be granted both explicitly.

Active accounts need no suspension association. Persist each suspension/unsuspension action with target, Admin actor, timestamp and reason. User.suspended is the current enforcement state; the many-to-many association records responsible actors, while the audit log preserves repeated actions. Deny suspended users at login, refresh and protected access, including requests with an otherwise-valid JWT. Revoke refresh state; do not rely on token expiry alone. Failure to determine suspension state must not grant protected access.

### Exercise provenance and scoring

origin is IMPORTED, PROFESSOR_CREATED or AI_GENERATED. Professor author is optional; professor-created material requires the creating professor by application validation. Imported content retains source URL and acquisition timestamp; generated content retains generation timestamp and model/prompt version in provenance metadata. Do not include identifying student data in that metadata. Store exercise scoring fields and RubricStep records directly; rubricVersion names an immutable exercise-scoring version, not a separate Rubric entity.

Use chapter_skills, exercise_skills, course_summary_skills and exercise_hints junctions. Enforce a nonempty skill set for every exercise/summary, at most one summary per skill, and valid nonempty chapter membership per skill. Shared hints need a consistent stepOrder across their linked exercises; use distinct Hint records when order or wording differs. A chapter's professor validation is advisory and does not gate exercise publication.

Publication requires curriculum scope, complete statement and solution, applicable mathematical verification, and criterion points summing to totalPoints > 0. Failed/inconclusive candidates stay inaccessible to browsing, direct lookup and retrieval. Professor review of flagged submissions is unchanged: it follows the existing evidence, symbolic-precedence and serialized finalization rules.

For MVP, apply the final exercise score ratio to every distinct linked skill once. Initialize missing mastery to 0; new mastery = 0.7 * previous + 0.3 * ratio. attemptsCount increases once when the original valid submission is accepted; clarification/replay does not increment it. successRate uses finalized attempts only. Surrender produces neither a grade nor a mastery update. Pin linked skill IDs and exercise/scoring versions at submission so later edits cannot change attribution.

## Service and API contracts

Each service writes only its owned schema. Public traffic uses Nginx and Gateway. Auth routes are explicitly public/rate-limited; refresh authenticates its cookie against server state. Protected APIs validate JWT, role, ownership and suspension. Internal service calls require service authentication and do not trust browser-supplied user IDs.

| Boundary | Required contract |
|---|---|
| Auth | Register/login/refresh/logout; access token in response, refresh cookie HttpOnly + Secure in production; controlled SameSite/CSRF policy; atomic rotation and replay detection |
| Curriculum | Chapters, shared skills/summaries, prerequisite graph and SCC metadata; immutable IDs; optimistic version on writes |
| Exercise read | Current eligible statement; no full solution before submission/surrender; public rubric omits expected answers |
| Submission | exerciseId, ordered nonempty steps, idempotency key; return 202 + submissionId/revision; pin versions and skills |
| Feedback | Own submission only; PROCESSING/FLAGGED/GRADED with revision, criterion marks, supporting line references, symbolic outcomes and uncertainty reasons |
| Clarification | Expected revision + clarified lines + idempotency key; same submission and rubric; reject stale/final revisions |
| Professor review | Existing permitted review behavior; expected revision and justified criterion changes; serialize with AI finalization |
| Administration | ROLE_ADMIN account/role/track actions; ROLE_PROFESSOR pedagogical actions; auditable mutations |

Publish OpenAPI contracts before implementation. Consistent errors: 400 malformed input, 401 absent/invalid authentication, 403 denied role/account, 404 unavailable/not-owned resource where enumeration must be prevented, 409 revision/idempotency conflict, 422 domain validation, 429 throttling, 503 temporary dependency failure. Validation must not publish events. The same idempotency key with a different payload is a conflict.

## Event and transaction contracts

Envelope: eventId, eventType, schemaVersion, occurredAt, aggregateId, aggregateRevision, correlationId, payload. Partition submission events by submissionId and content events by exerciseId. Consumer retries must tolerate duplicates; ordering is not a substitute for revision checks.

- submission.created: submissionId, revision, exerciseId/version, rubricVersion, ordered steps. The progress transaction persists submission, pinned skills, attempt counters and outbox together.
- grading.completed: submissionId, revision, exercise/scoring versions, totalScore, maxPossibleScore and verification summary. Only final grades emit this event. The grading transaction persists final feedback and outbox together.
- exercise.updated: exerciseId, version and publication state. RAG checks authoritative current state before idempotent upsert/removal; stale events cannot restore withdrawn content.

Commit offsets only after durable handling. An outbox relay marks delivery after broker acknowledgement; duplicate delivery is expected. Progress stores a unique receipt by submissionId and all linked-skill updates in one transaction. Register new revisions idempotently before dispatch; persisted pending commands recover crashes between service calls. A final grade and a new revision cannot both win. Store pending recommendation refreshes durably when mastery changes so a crash after offset commit does not lose recommendations.

Bound transient retries with backoff and jitter; preserve durable work. Define a quarantine/replay procedure for permanently invalid messages and alert an operator. Quarantine is an operational mechanism, not a final grade or a provisional mathematical verdict. Load-test timeouts and retry budgets before freezing production values.

## Retrieval and AI contracts

OUT_OF_PROGRAM requires an explicit curriculum violation. INSUFFICIENT_CONTEXT means missing, weak, stale or conflicting support. DEPENDENCY_UNAVAILABLE means an operational failure. Similarity alone cannot prove scope exclusion. Ask for clarification or return an honest inability to answer when evidence is inadequate. Calibrate retrieval thresholds against held-out in-program, out-of-program and unanswerable queries.

Prefer eligible existing exercises for recommendations. If generation is needed, progress-service calls generator-service; only content-service's successful publication permits recommendation. There is no direct progress-to-Groq path. Sanitize external requests and tracing; withhold payloads that cannot be safely sanitized. Groq output cannot override a proven symbolic verdict. Confidence alone cannot finalize a grade.

Use runtime-appropriate resilience: Java libraries on Java boundaries, Python timeouts/retries/circuit breakers on Python boundaries. Verify pinned versions and provider model availability at implementation kickoff; illustrative version tables are not verified current deployment locks.

## Delivery backlog and gates

Assign one accountable owner and effort estimate to every row at kickoff. Record available developer-days, dependencies and a contingency reserve before accepting the eight-week target. Do not interpret an empty owner assignment as a committed schedule.

| Target | Delivery | Exit evidence |
|---|---|---|
| Week 1 | First: AI-assisted Alloschool discovery and representative extraction proof (workflow 0.0); then Compose, contracts, migrations and polynomial fixtures | Verified source/resource manifest, storage/extraction contracts, coverage report; fresh-machine setup; repeatable seeds and API/event examples |
| Week 2 | Polynomial end-to-end PoC with actual AI/SymPy | Correct, alternative, partial and inconclusive working; hint/surrender paths; final-only mastery; replay leaves results unchanged |
| Week 3 | Design and capacity gate; SCC unlocking, provenance and permissions | Cycle/bootstrap tests; documented failures; revised estimates and scope; contracts ready |
| Week 4 | Auth, curriculum, validated content and practice | Suspension/role/ownership tests; full-year UI structure; safe hints; unavailable-content exclusion |
| Week 5 | Durable grading, clarification and unchanged professor-review capability | Crash/replay tests; revision races; provisional feedback; outbox recovery |
| Week 6 | Recommendations, Professor/Admin screens, full-year data audit | Existing-first recommendations; publication rejection; role matrix E2E; content coverage report |
| Week 7 | Integration, performance, security and restore | Measured latency/concurrency; regression report; backup restore; secret/privacy checks |
| Week 8 | Release candidate, deployment and handoff | E2E pass, migration/rollback rehearsal, operator runbook, known limitations and release approval |

Prepare both semesters' inventory and UI in parallel with the PoC. Audit content coverage per chapter rather than assuming scraping yields complete/usable material. Alloschool is the planned primary source; preserve provenance and apply the existing acquisition rules.

If capacity slips, defer UI polish, optional visualization refinements and additional exercise volume above the agreed minimum. Any reduction of a stated CDC requirement requires an explicit scope decision. Never trade away grading integrity, access control, durable submissions, publication validation or replay correctness. Full-year coverage and automated generation are not silently removed from MVP.

## Verification and release

Required regression cases: correct and alternative working; proven mismatch; undecidable algebra; missing criterion; malformed input; empty submission; three progressive hints; surrender; unsafe external payload; insufficient context versus scope violation; duplicate/stale events; failure after DB commit and before acknowledgement; concurrent clarification/professor review/finalization; multi-skill updates; cycle entry and external prerequisites; suspended JWT; privileged self-registration; rejected generated solution; withdrawn-vector retrieval.

Use deterministic model fixtures in PR tests and real models in the held-out evaluation. Report exact criterion/total agreement, false positives, provisional rate, sample sizes and uncertainty; small fixtures do not establish a rare-error target. Run the CDC performance and availability checks under representative workloads. Coverage percentages alone do not establish correctness.

Setup runbook must identify supported runtime versions, environment variables without secrets, Compose startup/health checks, migration ordering, seed command, test commands and shutdown. Deploy staging first; rehearse backup restore and forward/rollback strategy. Separate a single-node development deployment from production availability claims; a replication-factor value alone does not remove single points of failure.

Required handoff evidence is produced during development: passing CI, measured evaluations, restored backup, deploy/rollback logs and operating procedures. This documentation does not claim those tests have already passed.


## Phase 0 kickoff order

Workflow section 0.0 is the mandatory first data task: browse and verify the actual source hierarchy, inventory resources, prove representative extraction and freeze storage mappings before bulk ingestion. `make data-prepare` is a proposed single orchestration entry point with resumable stages, not an existing implemented command or a guarantee of one-pass perfection. No completed full-site crawl is claimed.
