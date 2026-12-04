.PHONY: help dev test data-prepare scrape data-audit migrate pipeline-test phase1-test seed-sql

help:
	@echo "AITutor — development and acceptance targets"
	@echo "  make dev            build and start the local Compose stack"
	@echo "  make test           build and run Phase 1 acceptance and Phase 0 pipeline tests"
	@echo "  make data-prepare   full resumable Phase 0 pipeline (fetch -> ... -> audit)"
	@echo "  make scrape          fetch-only (PDFs + figures)"
	@echo "  make data-audit      produce the Phase 0 audit report"
	@echo "  make pipeline-test   run the data-pipeline test suite"
	@echo "  make migrate         apply pending Flyway migrations"
	@echo "  make seed-sql        regenerate the Phase 0 seed migration"

PIPELINE := data-pipeline
COMPOSE = docker compose --env-file .env.dev -f infra/docker/docker-compose.yml -f infra/docker/docker-compose.app.yml

data-prepare:
	$(MAKE) -C $(PIPELINE) run-all

scrape:
	cd $(PIPELINE) && python run_pipeline.py --stage fetch

data-audit:
	cd $(PIPELINE) && python run_pipeline.py --stage audit

pipeline-test:
	cd $(PIPELINE) && python -m pytest tests/ -q

migrate:
	$(COMPOSE) run --rm --build user-service --spring.main.web-application-type=none

seed-sql:
	cd $(PIPELINE) && python ingester/db_ingester.py --sql-only

dev:
	$(COMPOSE) up -d --build --wait

test: phase1-test pipeline-test

phase1-test:
	mvn --batch-mode verify
	npm --prefix apps/web run lint
	npm --prefix apps/web run format:check
	npm --prefix apps/web run build
	python -B scripts/phase1_acceptance.py --browser
