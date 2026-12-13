.PHONY: help dev dev-full stop-full check check-app web-check jvm-check acceptance test data-prepare scrape data-audit migrate pipeline-test phase1-test seed-sql

help:
	@echo "AITutor — development and acceptance targets"
	@echo "  make dev            build and start the local Compose stack"
	@echo "  make dev-full       start the full app and seed the reviewed catalogue"
	@echo "  make stop-full      stop the full stack and preserve its volumes"
	@echo "  make check          verify Java, web, backend and pipeline code"
	@echo "  make acceptance     run isolated service and browser journeys"
	@echo "  make test           build and run Phase 1 acceptance and Phase 0 pipeline tests"
	@echo "  make data-prepare   full resumable Phase 0 pipeline (fetch -> ... -> audit)"
	@echo "  make scrape          fetch-only (PDFs + figures)"
	@echo "  make data-audit      produce the Phase 0 audit report"
	@echo "  make pipeline-test   run the data-pipeline test suite"
	@echo "  make migrate         apply pending Flyway migrations"
	@echo "  make seed-sql        regenerate the Phase 0 seed migration"

PIPELINE := data-pipeline
COMPOSE = docker compose --env-file .env.dev -f infra/docker/docker-compose.yml -f infra/docker/docker-compose.app.yml

FULL_COMPOSE = $(COMPOSE) -f infra/docker/docker-compose.phase2.yml
MVN_ARGS ?=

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

dev-full:
	@test -f .env.dev || { echo "Copy .env.dev.example to .env.dev and fill in the local credentials (see README.md)."; exit 1; }
	$(FULL_COMPOSE) up -d --build --wait
	$(FULL_COMPOSE) run --rm catalogue-seed

stop-full:
	$(FULL_COMPOSE) down

test: phase1-test pipeline-test

jvm-check:
	mvn --batch-mode $(MVN_ARGS) verify

web-check:
	npm --prefix apps/web run lint
	npm --prefix apps/web run format:check
	npm --prefix apps/web run build

check-app: web-check pipeline-test
	python -B -m pytest apps/phase2/tests -q

check: jvm-check check-app

phase1-test: jvm-check web-check
	python -B scripts/phase1_acceptance.py --browser

acceptance:
	python -B scripts/phase1_acceptance.py --browser
	HF_HUB_DISABLE_XET=1 python -B apps/phase2/provision_models.py
	AITUTOR_MODELS_OFFLINE=1 python -B scripts/phase1_acceptance.py --phase2 --browser
