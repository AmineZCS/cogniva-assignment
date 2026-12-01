
# Note

**Result.** 10/10 on all 8 scored fields with `gemini-3.1-flash-lite`, at about $0.0005 per invoice at list price. The eval doesn't score rejection reasons, but I checked the three rejected invoices by hand and each reason matches the cause (sum mismatch, invalid date, missing invoice number). A second run had identical token counts on the 9 invoices that completed in both runs.

## What went wrong, and what I corrected

- **My spec had no retries and no timeout on the LLM call.** I cut them to keep the scope small. The first live run lost invoice_04 to a free-tier `503 high demand`. I changed the spec first (`7c15cb6`), then the agent implemented retries on 429 and 5xx with backoff (`1355a56`).
- **The eval then hung and crashed on a client timeout.** The agent made the eval record the failure and keep going, which was right, but it also raised the eval's timeout from 120s to 300s, and the agent itself said that only treats the symptom. The likely cause was that the Gemini call had no timeout. The run logs were gone, so I couldn't confirm it. I added a 30s timeout on each call and a log line per retry. Timeouts return 502 without a retry. The next run scored 10/10.
- **Assumptions the agent flagged and I checked:** it took the model ID and pricing from web results. The eval proved the model ID works, and I checked the pricing against Google's pricing page. It also published Postgres on port 5432 beyond the spec, for `make test`. It skipped the manual extraction check in T4 because it had no key, and my eval run covered that check.

I didn't tune the prompt or code to the samples. The spec states only the general rules, and the model handled the tricky cases on its first try.

## With two more days

- A harder eval set: ambiguous US vs EU dates, multi-page invoices, OCR noise. 10 easy samples don't prove the system is robust.
- Score `rejection_reason` in the eval.
- Compare models with the same eval: a weaker Gemini model (2.5 Flash-Lite), a stronger one, and an open-source model run locally (e.g. through Ollama) behind the existing `Extractor` protocol. One table with accuracy per field, latency and cost per document, to pick the cheapest model that holds 10/10, and to have an offline option with no API limits.
- A fallback model on 503 or timeout, chosen from that comparison.
- A check that extracted identifiers appear in the source text, to catch hallucinated values.
- Alembic migrations, an async API, and processing in batches.
