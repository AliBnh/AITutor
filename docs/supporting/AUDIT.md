# Reconciliation audit — approved decisions, 2026-12-01

The user resolved the earlier choices with 1B, 2A, 3A, unchanged professor review, 5A–12A, 13B and 14A. HANDOFF.md provides the concrete implementation contracts. Cycles are intentionally supported through SCC-based unlocking; mandatory incoming skill multiplicity is preserved. Suspension becomes optional history; professor authorship is optional and exercise provenance is explicit. Chapter validation is advisory.

## Diagram preservation

Only the class diagram suspension multiplicity and exercise provenance/authorship were authorized to change. Use-case, architecture and sequence diagram files remain unchanged. Their exports are preserved as well. The requested extends/includes labels remain nonstandard presentation wording.

## Frozen sequence differences — use HANDOFF.md when implementing

- SD02/SD08 prerequisite checks must use the cycle-aware contract rather than treating every edge as an independent blocking prerequisite.
- SD12's note about mandatory 1..* suspended-by Admin links is superseded by optional suspension history.
- SD09 does not show the new explicit provenance fields; persist them as specified in the handoff.
- SD01 abbreviates authentication and is not a complete suspension/refresh/security contract.

No diagram edits were made to conceal these differences. Full visual consistency would require further explicit authorization to change those diagrams.

## Verification scope

Documentation changes and PlantUML compilation can be checked now. Software behavior, capacity, provider versions, grading accuracy, restore and release readiness require implementation evidence. main.pdf remains historical. Professor review behavior has not been redesigned.

---

## Follow-up Architectural & Operational Decisions (2026-12-01)

The user approved **1A, 2A, 3A, 4A** and confirmed the target runtime constraints:

- **1A — Hint Source of Truth:** Serve pre-authored/validated `Hint` records from `content-service` first when available; fall back to `tutor-agent` (RAG + Groq) only when static hints are missing or for follow-up clarifications.
- **2A — Practical DB Multiplicities (`CLASS DIAG.puml`):** Relax `skill_prerequisites` dependent-side multiplicity to `0..*` in the database (allowing terminal/leaf skills while preserving SCC-based cycle support) and relax `chapter_validations` to `0..*` at seed time so all 15 chapters can be seeded before Professor accounts validate them.
- **3A — Phase 0 SymPy Parseability Gate:** Apply the `>= 90%` SymPy parseability gate to algebraic/symbolic criteria and chapters; classify pure geometry/proof criteria as `NOT_APPLICABLE` for SymPy with explicit narrative rubric guidance.
- **4A — Immediate Suspension Enforcement:** `user-service` maintains a `noeviction` Redis key (`suspended:{userId}` / revocation state) checked fail-closed by `api-gateway` on every protected request so a suspended user's unexpired JWT is rejected immediately.
- **5 — Hardware & Runtime Constraints:** Development and local Docker Compose stack must run on a **16 GB RAM laptop with no GPU**, using **Groq Cloud API** for LLM inference (API key provided later). Lightweight/resource-bounded container settings, CPU-friendly embedding/reranking choices, and lazy/optional heavy services must be accounted for in `storage-map.md` and `infra/docker/docker-compose.yml`.
- **6 — Pending Operational Details:**
  - *PII Sanitization (BR-04):* Define deterministic regex/pattern redaction vs. hard rejection criteria for unsanitizable payloads before external Groq/LangSmith calls.
  - *Embedding Runtime (`nomic-embed-text-v1.5`):* Validate whether CPU-local inference fits within the 16 GB RAM Docker budget alongside Java/Kafka/Qdrant/Postgres/Redis/MinIO or if a lighter/API-backed option is needed.
