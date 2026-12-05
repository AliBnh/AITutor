# Phase 2 curriculum and content

The Spring gateway exposes the curriculum and content APIs. The three Phase 2 services use FastAPI and share an image. Separate entry points own curriculum reads and writes, exercise reads and publication, and internal retrieval. This lets the runtime reuse the Phase 0 Python verification and outbox code.

## Run and verify

- Install `apps/phase2/requirements.txt` into an isolated Python environment and install the Phase 1 browser test requirements. Build Maven and the web app. Run `python -B -m pytest apps/phase2/tests -q` and `python -B scripts/phase1_acceptance.py --phase2 --browser`.
- The acceptance harness starts a fresh Compose project with PostgreSQL, Redis and Qdrant, applies Flyway migrations, provisions synthetic users, imports the curated catalogue twice, then tests the gateway, services and browser. It removes the test stores afterward.
- A new development environment combines `infra/docker/docker-compose.yml`, `infra/docker/docker-compose.app.yml` and `infra/docker/docker-compose.phase2.yml` using `--env-file .env.dev`. Start the services, then run the one-shot `catalogue-seed` service. The seed refuses unresolved legacy course links. Keep the existing data volumes untouched during validation.
- The first model load needs the free Nomic embedding and BGE-M3 INT8 reranking weights in the local model cache. Set `AITUTOR_MODELS_OFFLINE=0` to populate the cache where network access is permitted. Set it to `1` for acceptance using the provisioned cache. The observed BGE INT8 weight revision was `6f5ff65298512715a1e669753bc754d2bc8f367b`, SHA-256 `912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d`.
- Phase 2 CI uses the existing required `phase1` job name so the main and develop branch rules cover the expanded suite.

## Acceptance boundaries

Student exercise reads use a projection containing the public statement, identifier, version and difficulty. Rubrics return only point allocations. The authoritative eligibility view requires a current passing decision and in-program skill links. Retrieval combines Nomic, BM25, reciprocal-rank fusion and the multilingual cross-encoder, then rechecks candidate versions against PostgreSQL. The held-out query set measures recall at five by chapter and exercises explicit scope and missing context separately.

The Phase 0 content catalogue includes 15 reviewed course summaries and 150 eligible exercises. Professor writes require the Professor grant. Exercise revisions archive the replaced version, lock expected revisions, recalculate the decision and enqueue publication or removal through the transaction outbox. Exact automatic math checking of new Professor content currently covers the supported quadratic template. Other newly authored forms stay in an inconclusive draft state for a future verifier.

The prerequisite graph uses strongly connected components and applies the approved external prerequisite rule in its graph logic. The future progress service will provide individual mastery to the student UI.
