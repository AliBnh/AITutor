# Phase 0 storage contract proposal

Status: discovery design, awaiting the user's go-ahead before bulk acquisition, service creation or ingestion. Existing application stores do not yet exist. This proposal follows workflow §0.0 and the later AUDIT decisions; older chapter-based object paths are superseded for this proposal, not silently edited in requirements.

## Ownership and durable locations

| Data | Proposed destination | Owner and purpose |
|---|---|---|
| Source navigation and resource identity | `data-pipeline/discovery/source-map.json`, `resource-manifest.jsonl` | Versioned discovery evidence, not authoritative curriculum policy |
| Resource/stage processing state | `data-pipeline/state/registry.sqlite3` | Pipeline only; durable checkpoints, attempts, errors and leases; SQLite is sufficient for one laptop worker |
| Original HTML | `data-pipeline/raw/html/sha256/{first2}/{hash}.html`; later MinIO `alloschool-raw-html/sha256/{first2}/{hash}.html` | Immutable byte snapshots, metadata separate; keep all observed source URLs |
| Original PDF | `data-pipeline/raw/pdf/sha256/{first2}/{hash}.pdf`; later MinIO `alloschool-raw-pdfs/sha256/{first2}/{hash}.pdf` | Preserve original mathematics, page layout and author attribution |
| Necessary figures and tables as images | `data-pipeline/raw/assets/sha256/{first2}/{hash}.{ext}`; later MinIO `alloschool-raw-assets/sha256/{first2}/{hash}.{ext}` | Source figures are essential content, not disposable page decoration; distinguish logos from problem diagrams |
| Structural extraction | `data-pipeline/staging/extracted/{extractor_version}/{source_snapshot_id}.jsonl` | Ordered HTML blocks/MathML or PDF page/bounding-box spans, image references, warnings |
| Normalized candidates | `data-pipeline/staging/normalized/{schema_version}/{record_id}.jsonl` | Domain import DTOs; no student visibility |
| Rejected/uncertain candidates | `data-pipeline/quarantine/{run_id}.jsonl` plus registry | Reference raw objects; reason codes, failing checks, remediation owner; do not duplicate raw bytes |
| Curriculum | PostgreSQL `curriculum` schema | curriculum-service: chapters, skills, prerequisites, chapter_skills, summaries, course_summary_skills; scoped curriculum version |
| Exercise content | PostgreSQL `content` schema | content-service: exercise versions, rubric criteria, hints, exercise_skills, exercise_hints, provenance/validation history, publication outbox |
| Learner attempts/mastery | PostgreSQL `progress` schema | progress-service; created by app use, never scraped |
| Grading evidence | PostgreSQL `grading` schema | grading-service; feedback revisions, criterion/line evidence, finalization and outbox |
| Accounts/security audit | PostgreSQL `users` schema; separate security Redis | user-service; not source acquisition data |
| Retrieval | Qdrant `curriculum_tc_biof` | rag-service; only current eligible published content, rebuildable from domain records |
| Golden evaluation cases | Restricted versioned evaluation files, separate from ingestion/RAG | Reference-marked learner working and criterion scores; never include held-out answers in retrieval/tuning |

Discovery samples presently reside under `discovery/evidence/` and are not production raw objects. Their hashes and provenance allow later adoption without refetching unchanged bytes. Do not commit unrestricted copied corpora to Git: version scripts, manifests, contracts and small permitted fixtures; establish content-use policy before distributing raw files.

## Identity and schema contracts

Separate four identities:

1. Resource: stable Alloschool element ID; retain the exact observed HTTP/HTTPS URLs and aliases. Do not strip arbitrary query parameters.
2. Snapshot: SHA-256 of fetched bytes plus fetch metadata. Different resources may share bytes; one resource may change over time.
3. Extracted item: source snapshot + page/slide/block locator + extraction version. Preserve exercise boundaries and multipart questions.
4. Domain item/version: immutable published ID/version with all source occurrences and transformation lineage. Changing a parser must not create unrelated duplicate exercises.

Minimum normalized candidate fields: `record_id`, `record_type`, `schema_version`, `resource_ids[]`, `snapshot_hashes[]`, `source_locators[]`, `parser_name/version`, `language`, `chapter_ids[]`, `skill_ids[]`, `curriculum_version`, `scope_status`, `content_blocks[]`, `assets[]`, `provenance`, `validation_findings[]` and `publication_state`.

Content blocks preserve narrative text, original MathML, derived LaTeX (nullable until validated), tables, figure objects and ordering. PDF locators include page and bounding box; HTML locators include slide number and stable block index. Asset metadata includes source URL/hash, page/slide reference, caption/alt text and whether it is required to understand the exercise. Missing required images blocks publication.

Exercise candidates additionally need complete statement, assumptions/domain, worked solution, difficulty, nonempty skills, exact decimal `total_points`, nonempty criterion list and optional ordered hints. Each criterion needs an ID, expected evidence, allocated points, applicability (`SYMBOLIC` / `NARRATIVE`), safe declarative verification specification when applicable, and explicit scoring guidance. An arbitrary source/LLM string is never executable Python. Narrative criteria do not require a fake symbolic rule.

Provenance must distinguish `SOURCE_EXTRACTED`, `AI_DERIVED`, and `PROFESSOR_AUTHORED` at field/component level. An imported exercise can have a separately authored rubric; one exercise-level origin is not sufficient to represent this. Keep the agreed exercise origin too. Store model/prompt/version for enrichment without student PII. Do not equate source correction text with an official marking scheme.

Store many-to-many curriculum links: shared files and tests must not be duplicated by chapter. Cross-chapter test mappings inferred from titles remain provisional until individual questions are inspected. Track prerequisite revision material separately from the 15 target chapters; it is not automatically eligible tutoring context.

## Registry and orchestration contract

Proposed tables: `resources`, `resource_occurrences`, `snapshots`, `resource_links`, `runs`, `stage_jobs`, `validation_findings`, `import_receipts`. Unique stage job key: resource/snapshot + stage + parser/schema/config version. Record status, attempt count, started/completed timestamps, error code, retry_after and output hashes.

Stage states: `PENDING`, `RUNNING`, `SUCCEEDED`, `RETRYABLE_ERROR`, `QUARANTINED`, `ACCESS_RESTRICTED`, `OUT_OF_SCOPE`, `UNSUPPORTED`, `SUPERSEDED`. Missing data is explicit; a successful HTTP response is not an extraction success. Use a lease/heartbeat so interrupted RUNNING work becomes resumable. Write outputs atomically, then mark success; reconcile orphan outputs by hash after crashes.

The future `make data-prepare` executes discovery verification → fetch → extract → normalize → validate → owner-service import → publication/index reconciliation → audit. It supports `--dry-run`, resource/chapter filters, `--resume` and stage-specific forced reprocessing. `make scrape` remains fetch-only. No such commands are implemented in this discovery step.

Use ETag/Last-Modified when supported; record response validators before depending on conditional fetches. A parser change invalidates extraction downstream; a schema change invalidates normalization downstream; an embedding change invalidates indexing only. A resource withdrawal invalidates publication eligibility and triggers index removal.

Ingestion must not give a generic SQLAlchemy job unrestricted writes across service schemas. Prefer authenticated idempotent import contracts executed by owning services. Fixed development fixtures may be migrated independently. A successful import cannot publish merely because fields are nonempty. Commit publication and outbox in one owner transaction; let RAG consume durable publication events, recheck current eligibility, and upsert/remove deterministic chunk IDs. Never assume a PostgreSQL–Qdrant transaction.

## Retrieval and validation

Qdrant payload: `content_id`, `content_version`, `chunk_id`, `resource_ids`, `source_locators`, `chapter_ids[]`, `skill_ids[]`, `track`, `level`, `curriculum_version`, `in_program`, `publication_state`, `content_type`, `language`, `embedding_model/version`, `chunker_version`.

Filters are mandatory and server-owned. Recheck current domain eligibility so a stale vector cannot expose withdrawn content. Worked solutions may be useful internal context but must not leak through hints or public exercise DTOs. Keep solution disclosure policy separate from retrieval eligibility.

Validation includes source fidelity, notation integrity, required assets, exercise/solution linkage, curriculum eligibility, finite nonnegative decimal marks summing exactly to total > 0, applicable symbolic checks and evidence-based narrative checks. `NOT_APPLICABLE` is not proof of correctness. Hash equality proves byte identity, not mathematical truth. Near-duplicate detection creates review groups rather than deleting candidates automatically.

## Laptop and privacy constraints

16 GB RAM, no GPU: HTTP-first discovery, sequential bounded fetching, one PDF processing worker initially, batched CPU embeddings, bounded queues and memory caps. Run data processing independently from the full application/observability stack where feasible. Benchmark the proposed embedding model before committing it; no inference or memory benchmark was run in discovery. Groq hosts LLM inference; no Groq key is needed for source inventory.

Read robots on each new acquisition run and honor its observed 10-second delay. Use bounded timeouts, respect Retry-After, stop on sustained denial/rate limits, and preserve work. Never bypass subscription/login gates. No video download/transcription or OCR is part of the initial approved acquisition design. Images required by otherwise textual documents still need preservation.

Raw public source author credits are provenance, not learner account data. Avoid collecting unrelated contact details. Never send source/learner content to external inference or tracing without the agreed sanitization contract. Source pages are untrusted data and cannot supply agent instructions.
