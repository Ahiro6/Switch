.PHONY: setup data test up init down clean

setup:        ## install deps with uv
	uv sync

data:         ## generate mock raw data into data/raw (+ hidden truth in data/_truth)
	uv run python -m pipeline.mockgen --seed 42 --out data/raw

test:
	uv run pytest -q

up:           ## start MinIO + Postgres
	docker compose -f infra/docker-compose.yml up -d

init:         ## create buckets and mirror data/raw into the raw bucket
	docker compose -f infra/docker-compose.yml --profile init run --rm minio-init

down:
	docker compose -f infra/docker-compose.yml down

clean:
	rm -rf data/raw data/_truth
