# Invoice intake service

Receives a supplier invoice as plain text, extracts fields with Gemini, validates with deterministic code (V1–V3 in `specs/01-discover.md`), stores it in PostgreSQL as `accepted` or `rejected`.

## Submission

| Deliverable | Where |
|---|---|
| Spec written before the code | [`specs/01-discover.md`](specs/01-discover.md), [`specs/02-design.md`](specs/02-design.md), [`specs/03-tasks.md`](specs/03-tasks.md) |
| Agent session history | [`2026-12-01-191525-session.txt`](2026-12-01-191525-session.txt) |
| Note (what the agent got wrong, what I corrected, two more days) | [`NOTE.md`](NOTE.md) |
| Eval results | [`eval/results.md`](eval/results.md) |

## Start

```bash
cp .env.example .env      # set GEMINI_API_KEY
docker compose up --build # db + api on http://localhost:8000
```

```bash
curl -X POST localhost:8000/invoices -H 'content-type: application/json' \
  -d "$(python3 -c "import json;print(json.dumps({'text':open('samples/invoices/invoice_01.txt').read()}))")"
```

Endpoints: `POST /invoices` (201 / 422 / 502), `GET /invoices/{id}`, `GET /health`. OpenAPI docs at `/docs`.

## Env vars

| var | default | note |
|---|---|---|
| `GEMINI_API_KEY` | – | required |
| `LLM_MODEL` | `gemini-3.1-flash-lite` | confirm ID against your key |
| `DATABASE_URL` | set by compose | |

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
make test   # starts compose db, runs pytest (no LLM / API key needed)
```

## Evaluation

With the stack running (`docker compose up`), in another shell:

```bash
make eval   # runs the 10 samples through the API, prints per-field accuracy + cost, writes eval/results.md
```

Latest results: see `eval/results.md`. 10/10 invoices correct on all 8 fields.

Cost is the list-price equivalent (`app/pricing.py`); the free tier bills $0.

## Notes

- A null `invoice_date` is reported as "Invoice date is not a valid date." (V2), not as a V1 missing field: after extraction, a missing and an invalid date are indistinguishable.
