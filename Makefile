.PHONY: setup data pipeline pipeline-no-pg dev dbt-test test up init down clean

export DBT_SEND_ANONYMOUS_USAGE_STATS=False

setup:            ## install deps with uv
	uv sync

data:             ## generate mock source files into data/lake/raw (+ hidden truth in data/_truth)
	uv run python -m pipeline.mockgen --seed 42 --out data/lake/raw

pipeline:         ## raw -> Bronze -> Silver -> Gold -> Parquet -> Postgres (needs `make up`)
	uv run python -m pipeline.run_local

pipeline-no-pg:   ## same, without the Postgres load
	uv run python -m pipeline.run_local --no-postgres

dev:              ## Dagster UI at http://localhost:3000
	uv run dagster dev -m pipeline.orchestration.definitions

dbt-test:         ## re-run dbt tests against the existing warehouse
	cd pipeline/dbt_switch && uv run dbt test --profiles-dir .

test:
	uv run pytest -q

up:               ## start MinIO + Postgres
	docker compose -f infra/docker-compose.yml up -d

init:             ## create buckets and mirror data/lake/raw into the raw bucket
	docker compose -f infra/docker-compose.yml --profile init run --rm minio-init

down:
	docker compose -f infra/docker-compose.yml down

clean:
	rm -rf data pipeline/dbt_switch/target pipeline/dbt_switch/logs
