# 01 — Discover: what we are building and why

## Purpose

A small document intake service. It receives a supplier invoice as plain text, extracts its fields with a language model, validates the result with deterministic rules, and stores it in PostgreSQL as either **accepted** or **rejected** (with a reason).

## Scope

- One HTTP endpoint that takes invoice text and returns structured fields.
- LLM-based extraction (Gemini, free tier).
- Deterministic validation in code, not by the model.
- Persistence of every processed invoice (accepted and rejected) in PostgreSQL.
- One command that runs the 10 sample invoices, compares with `expected.json`, and prints per-field accuracy and cost per document.
- One command that starts the whole service in containers.

## Non-goals

- PDF, image, or OCR input. Text only.
- Authentication, multi-tenancy, rate limiting.
- A UI.
- Editing or re-processing stored invoices.
- Multiple LLM providers.
- Database migrations tooling (schema is created on startup).

## Input contract

`POST /invoices`

```json
{ "text": "<raw invoice text>" }
```

- `text` is required and non-empty. Otherwise `422`.

## Output contract

The endpoint returns the stored record:

```json
{
  "id": "uuid",
  "status": "accepted | rejected",
  "rejection_reason": "string | null",
  "supplier_name": "string | null",
  "invoice_number": "string | null",
  "invoice_date": "YYYY-MM-DD | null",
  "currency": "ISO 4217 code | null",
  "total": "decimal | null",
  "tax_amount": "decimal | null",
  "line_items": [
    { "description": "string", "quantity": "decimal", "unit_price": "decimal", "amount": "decimal" }
  ],
  "usage": { "model": "string", "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0 }
}
```

Status codes:
- `201` — invoice processed and stored (accepted **or** rejected; rejection is a business outcome, not an HTTP error).
- `422` — request body invalid.
- `502` — the LLM call failed or returned output that does not match the schema. Nothing is stored.

`GET /invoices/{id}` returns a stored record. `GET /health` returns `200` when the app and database are reachable.

## Normalization rules

Taken from the sample set's rules:

| Field | Rule |
|---|---|
| `invoice_date` | ISO format `YYYY-MM-DD`. `null` when the date written on the invoice is not a valid date. |
| `currency` | ISO 4217 code (e.g. SAR, USD, EUR, DZD), whatever symbol or abbreviation the invoice uses. |
| Numbers | Plain decimals with two places. Invoices use different number formats (thousands separators, decimal commas). |
| Discounts | A discount is a line item with a negative amount. |
| Missing fields | `null`. The model must not invent a value that is not on the invoice. |

## Validation rules (business invariants)

An invoice is **accepted** only when all of these hold. Otherwise it is **rejected**.

| ID | Rule |
|---|---|
| V1 | Required fields are present: `supplier_name`, `invoice_number`, `invoice_date`, `currency`, `total`. |
| V2 | `invoice_date` is a valid date. |
| V3 | `sum(line_items.amount) + tax_amount == total`, compared as decimals rounded to 2 places. A missing `tax_amount` counts as 0. |

## Rejection contract

- A rejected invoice is still stored, with `status = "rejected"` and a human-readable `rejection_reason`.
- If several rules fail, all reasons are reported, joined with `"; "`.
- Fields of a rejected invoice hold the values as written on the invoice (normalized per the rules above). They are not corrected or dropped.
- The original invoice text is stored with every record.

Reason wording (the cause matters, exact wording does not):

- V1: `Required field missing: <field>.`
- V2: `Invoice date is not a valid date.`
- V3: `Line items plus tax (<sum>) do not add up to the stated total (<total>).`

## Success criteria

- All 10 samples process end to end without errors.
- `run_eval` prints accuracy per field over the 10 samples, and cost per document.
- `docker compose up` starts the service from a clean clone, with only `GEMINI_API_KEY` set.
