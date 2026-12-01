# 03 — Tasks: execution and verification plan

Instructions for the coding agent:

- Read `01-discover.md` and `02-design.md` first. They are the source of truth.
- Do the tasks in order. Write the tests in a task before the code that makes them pass.
- Do not add features, endpoints, or dependencies that the specs do not ask for.
- Do not tailor prompts or code to individual sample invoices. Implement the general rules.
- Unit tests must not call the LLM or need an API key.
- After each task, run the tests and check its "Done when" before moving on.

## T1 — Scaffold

- Create the project layout from `02-design.md`, `pyproject.toml` (or `requirements.txt`), `.env.example`, `.gitignore`, `Makefile`.
- The provided sample invoices and `expected.json` are already in `samples/` (do not modify them).
- **Done when:** `pytest` runs (zero tests is fine) and `make` targets exist: `up`, `test`, `eval`.

## T2 — Schemas

- `schemas.py`: `LineItem`, `ExtractedInvoice`, `InvoiceRecord` (API response) as in `01-discover.md`. Money fields are `Decimal`.
- **Done when:** every entry of `samples/expected.json` parses into `ExtractedInvoice` without error (test).

## T3 — Validation (tests first)

- Write `tests/test_validation.py` first:
  - Each rule V1–V3 has at least one passing and one failing case.
  - Multiple failures produce multiple reasons.
  - Negative line amounts (discounts) are summed correctly.
  - Decimal comparison at 2 places (e.g. `0.1 + 0.2` vs `0.30` passes).
  - **Ground-truth check:** feed each entry of `expected.json` into `validate()`; the resulting status must equal the expected `status`.
- Then implement `validation.py`.
- **Done when:** all validation tests pass.

## T4 — Extractor

- `prompt.py`: system prompt stating the task and the normalization rules from `01-discover.md`.
- `extractor.py`: `Extractor` protocol, `GeminiExtractor` (structured output with `ExtractedInvoice` as schema, returns extraction + token usage), `FakeExtractor` for tests.
- `pricing.py`: `PRICING` dict and `cost_usd()` function, with a unit test.
- Confirm the model ID exists with the SDK before hardcoding the default.
- **Done when:** pricing test passes, and a manual call on one sample invoice returns a parsed `ExtractedInvoice` (note the output in the PR/commit message).

## T5 — Database

- `db.py`: SQLAlchemy model for the `invoices` table from `02-design.md`, `create_all` on startup, session helper.
- **Done when:** a test (against the compose Postgres) inserts and reads back a record with line items and decimals intact.

## T6 — API (tests first)

- Write `tests/test_api.py` first, using FastAPI's `TestClient` with `FakeExtractor`:
  - Valid extraction -> `201`, `status = accepted`, record stored.
  - Extraction failing V3 -> `201`, `status = rejected`, reason mentions the total.
  - Empty `text` -> `422`.
  - Extractor raises -> `502`, nothing stored.
  - `GET /invoices/{id}` returns the stored record; unknown id -> `404`.
- Then implement `main.py`.
- **Done when:** all API tests pass.

## T7 — Containers

- `Dockerfile` for the api, `docker-compose.yml` with `db` + `api` as in `02-design.md`.
- **Done when:** from a clean clone with `.env` set, `docker compose up` starts both services, `GET /health` returns `200`, and one `curl` with a sample invoice returns `201`.

## T8 — Evaluation script

- `scripts/run_eval.py` as specified in `02-design.md` (scoring rules, output table, cost per document).
- Write a unit test for the scoring function first (exact match, number formatting, line item mismatch, null vs null).
- **Done when:** `make eval` prints per-field accuracy over 10 invoices and cost per document. Save the output to `eval/results.md`.

## T9 — README

- How to start (`docker compose up`), how to run tests (`make test`), how to run the eval (`make eval`), required env vars, the latest eval results.
- **Done when:** a reader can go from clone to eval results using only the README.

## After T9 (human step)

Review the eval output. For each wrong field, decide whether the fix belongs in the prompt or in code, apply it, re-run the eval, and record the change and the before/after accuracy. These go in the submission note.
