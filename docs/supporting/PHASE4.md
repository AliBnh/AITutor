# Phase 4 grading and feedback

## Implemented workflow

An accepted attempt pins its exercise version, rubric version and links to skills. The same PostgreSQL transaction stores working, increments the attempt counter and enqueues the grading event. Surrender creates neither grading work nor mastery changes. V10 queues the original pending submissions from Phase 3 and counts those attempts once.

The grading worker relays the PostgreSQL outbox to Kafka with the submission UUID as the partition key. It reads the ordered evidence and pinned rubric from PostgreSQL, which keeps the student text out of the broker. It acknowledges broker offsets after durable handling. A stale or replayed grading event cannot overwrite a different revision. A finalization receipt makes consistent mastery updates once per finalized submission. A malformed envelope is stored with its topic, partition and offset in the quarantine table.

The student sees a provisional or final report with criterion-level outcomes, evidence line numbers and French explanations. The correction can be revisited by URL with the same authenticated account. A student can send replacement working for the flagged current revision. A Professor can retrieve flagged evidence and resolve only inconclusive criteria. Symbolic evidence takes precedence and review cannot overwrite a proved result. Every finalized Professor review retains its author and justification.

## Mathematical boundaries

The automatic checker supports explicitly attributed evidence such as `Critère 1: (6-4)/4` or `Critère 2: (x-2)(x+3)`. It applies the existing bounded typed rule vocabulary. Rational comparisons use SymPy after a bounded arithmetic parser. Other supported rule types use exact typed evaluators, including ascending coefficient lists for polynomials. Conflicting, missing or unsupported evidence stays provisional. The service does not evaluate arbitrary Python or SymPy expressions.

Narrative reasoning and unrecognized forms route to Professor review. With Groq configured, the worker can select one French teaching prompt for a flagged narrative criterion. It sends only terms from a fixed mathematical vocabulary, and accepts only a defined response category. It never changes numeric marks or the verification outcome. Its quota is shared with the tutor. The legacy synthetic golden set includes draft rubrics and mismatched statement/solution pairs and cannot establish grading accuracy. Curated typed-rule regression fixtures measure exact-check correctness. Automated free-form narrative scoring remains outstanding and requires independently checked exercises, rubrics and learner responses.

Three version-bound geometry proofs can also receive automatic marks. The proof for `G14-01` checks point membership, non-collinearity, and uniqueness of a plane in that order. The proof for `P04-05` checks the original ratio, the conditions for applying Thales, the image ratio and segment membership, then the midpoint conclusion. The proof for `P04-08` checks the orthogonal foot, the Pythagorean relation, strict inequality away from the foot, and equality at the foot. Conclusions without prerequisites stay provisional. These certificates are restricted to the exact reviewed statement and rubric. They work with a pinned statement snapshot when the exercise is revised.

A proof certificate is an explicitly labelled symbolic justification, alongside any explanatory writing. The proof regression set includes equivalent permutations and ratios, missing premises, swapped order, false hypotheses, conflicts, changed weights, and unrelated exercise versions. It establishes coverage for these proofs, not full-year narrative accuracy.

The legacy JSONL audit file has 70 cases across 31 source exercises. All 70 contain at least one imported draft criterion, and none carries a typed rule. Its four alternative-form cases and four inconclusive cases are too sparse to establish either alternative-method accuracy or safe abstention across the programme. These counts describe the file, independently of any model score.

Run `python -B scripts/phase4_benchmark.py` for the published exact-evidence regression over all 15 chapters. The script also measures free-form coverage on 50 original reference responses reserved outside the published catalogue. The exact run compares 1,615 variants across 323 typed criteria. The sealed free-form section currently reports ten expected abstentions and 40 unresolved cases. With `--require-free-form`, the script exits unsuccessfully while any decisive case remains unresolved. The normal CI run enforces exact-evidence correctness and rejects unexpected free-form finalizations with incorrect marks.

## Verification and operations

Run `python -B -m pytest apps/phase2/tests -q` and `python -B scripts/phase1_acceptance.py --phase2 --browser` after building the Java modules and web application. The isolated acceptance harness covers acknowledgement-independent grading handlers, clarification replay, current-revision enforcement, Professor role checks and once-only mastery receipts. A Docker smoke against the actual broker complements the isolated checks.

The Phase 2 Compose overlay starts the grading worker. Use the same database name for the practice service and worker. Set separate Kafka topic prefixes and consumer groups for development databases sharing a broker. An operator can inspect malformed deliveries in `grading.quarantined_deliveries` and reissue a corrected event with the authoritative submission UUID and revision. Keep the grading worker and Kafka topics private.
