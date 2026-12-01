# 02 — Design: how we build it

## Stack

| Concern | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Mature decimal/date handling, fast to build. |
| API | FastAPI | Small, typed, generates OpenAPI docs. |
| Runtime validation | Pydantic v2 | One schema used for the LLM structured output and the API contract. |
| LLM | Gemini via `google-genai` SDK | Free tier available, supports schema-constrained JSON output. |
| Model | `gemini-3.1-flash-lite` (set by `LLM_MODEL` env var) | Cheapest current model; extraction is a simple task. Confirm the exact model ID at build time. |
| Database | PostgreSQL 16, SQLAlchemy 2 | Required by the brief. Tables created with `create_all` on startup. |
| Tests | pytest | |
| Containers | Docker Compose | `docker compose up` starts db + api. |

## Request flow

```
POST /invoices {text}
  -> Extractor.extract(text)        # LLM call, returns ExtractedInvoice + usage
  -> validate(extracted)            # pure function, returns list of failure reasons
  -> status = accepted if no reasons else rejected
  -> store record in PostgreSQL
  -> return record (201)
```

Key separation: **the model extracts, code decides.** The model never decides `status`. Validation is a pure function with no I/O, so it is unit-testable without an API key.

## Project layout

```
app/
  main.py          # FastAPI app, routes
  schemas.py       # Pydantic models: ExtractedInvoice, LineItem, InvoiceRecord
  extractor.py     # Extractor protocol + GeminiExtractor
  prompt.py        # system prompt text
  validation.py    # validate(ExtractedInvoice) -> list[str]
  pricing.py       # model -> price per 1M tokens
  db.py            # engine, session, Invoice table
  config.py        # settings from env
scripts/
  run_eval.py
samples/           # copy of the provided invoices + expected.json
tests/
docker-compose.yml
Dockerfile
.env.example
Makefile
```

## LLM extraction

- One call per invoice. The system prompt states the task and the normalization rules from `01-discover.md`. The invoice text goes in the user message.
- Structured output: the response schema is the `ExtractedInvoice` Pydantic model. The SDK response is parsed into that model; a parse failure is a `502`.
- Temperature 0 (or the lowest the model allows) for repeatable results.
- `ExtractedInvoice` fields: `supplier_name`, `invoice_number`, `invoice_date` (ISO string or null), `currency`, `total`, `tax_amount`, `line_items[]`. All nullable except `line_items` (may be empty).
- `Extractor` is a `Protocol` with one method. Tests use a `FakeExtractor` that returns a fixed `ExtractedInvoice`. The app picks the real one from config.

## Validation

`validate(extracted: ExtractedInvoice) -> list[str]` implements V1–V3 from `01-discover.md`. All money is `Decimal`, quantized to `0.01` before comparing. No float arithmetic anywhere in validation.

## Cost tracking

- Read token counts from the Gemini response usage metadata (input tokens, output tokens, and thinking tokens if reported; thinking tokens are billed as output).
- `cost_usd = input_tokens * in_price / 1e6 + output_tokens * out_price / 1e6`, using a `PRICING` dict in `pricing.py` with an `as_of` date.
- The free tier bills $0. We report the **list-price equivalent** so the number is meaningful.

## Database schema

One table. Line items are stored as JSONB because they are always read with their invoice and never queried alone.

```sql
CREATE TABLE invoices (
  id               UUID PRIMARY KEY,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  status           TEXT NOT NULL CHECK (status IN ('accepted', 'rejected')),
  rejection_reason TEXT,
  supplier_name    TEXT,
  invoice_number   TEXT,
  invoice_date     DATE,
  currency         CHAR(3),
  total            NUMERIC(14, 2),
  tax_amount       NUMERIC(14, 2),
  line_items       JSONB NOT NULL DEFAULT '[]',
  raw_text         TEXT NOT NULL,
  model            TEXT NOT NULL,
  input_tokens     INTEGER NOT NULL,
  output_tokens    INTEGER NOT NULL,
  cost_usd         NUMERIC(12, 6) NOT NULL
);
```

## Containers

- `docker-compose.yml`: `db` (postgres:16 with a healthcheck) and `api` (built from `Dockerfile`, depends on `db` being healthy, port 8000).
- Config from `.env`: `GEMINI_API_KEY`, `LLM_MODEL`, `DATABASE_URL`. `.env.example` is committed; `.env` is git-ignored.
- `docker compose up` is the single start command.

## Evaluation (`scripts/run_eval.py`)

- Reads `samples/invoices/*.txt` and `samples/expected.json`.
- Sends each invoice to the running API (`POST /invoices`), one at a time. This tests the full path, including storage.
- Scores each of the 8 fields per invoice as correct or not:
  - Strings (`supplier_name`, `invoice_number`, `currency`, `status`): equal after trimming whitespace.
  - `invoice_date`: equal ISO string, or both null.
  - Numbers (`total`, `tax_amount`): equal as `Decimal` rounded to 2 places, or both null.
  - `line_items`: same count, and every line equal in order on all four fields (description as a string, the other three as decimals).
- A request that fails (non-201 response, timeout, or connection error) is recorded as a failure for that invoice (all its fields count as wrong) and the run continues with the next invoice. The run never aborts on a single failed request.
- Prints a table with accuracy per field (`correct / 10`), the per-invoice mismatches, the rejection reason next to each rejected invoice, and the cost per document (average and per invoice).
- One command: `make eval`, which runs `docker compose run --rm api python scripts/run_eval.py` against the running stack.

## Trade-offs

- **Code validates, model extracts.** Business rules must be deterministic and auditable. The model is only trusted for reading text.
- **Cheap model first.** Accuracy is measured, not assumed. If the eval shows a weak field, we fix the prompt or move that normalization into code, and measure again.
- **JSONB for line items** instead of a child table: simpler, enough for this scope.
- **Retry transient LLM errors** (HTTP 429 and 5xx) up to 3 times with exponential backoff (1s, 2s, 4s). Each LLM call has a 30s timeout. Any other error, or a final failure, returns `502`.
