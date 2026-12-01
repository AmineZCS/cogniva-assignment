.PHONY: up test eval

up:
	docker compose up --build

# Unit tests; DB tests use TEST_DATABASE_URL (compose db published on localhost:5432).
test:
	docker compose up -d --wait db
	TEST_DATABASE_URL=postgresql+psycopg://invoices:invoices@localhost:5432/invoices .venv/bin/python -m pytest -q

# Requires the stack running (`make up`).
eval:
	docker compose run --rm -T api python scripts/run_eval.py | tee eval/results.md
