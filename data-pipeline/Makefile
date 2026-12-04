.PHONY: run-all fetch normalize sympy golden ingest index minio audit test

run-all:
	python run_pipeline.py --all

fetch:
	python run_pipeline.py --stage fetch

normalize:
	python run_pipeline.py --stage normalize

sympy:
	python run_pipeline.py --stage sympy

golden:
	python run_pipeline.py --stage golden

ingest:
	python run_pipeline.py --stage ingest

index:
	python run_pipeline.py --stage index

minio:
	python run_pipeline.py --stage minio

audit:
	python run_pipeline.py --stage audit

test:
	python -m pytest tests/ -q
