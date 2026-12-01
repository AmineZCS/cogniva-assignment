from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Protocol

from app.prompt import SYSTEM_PROMPT
from app.schemas import ExtractedInvoice


class ExtractionError(Exception):
    """LLM call failed or returned output that does not match the schema."""


@dataclass
class ExtractionResult:
    invoice: ExtractedInvoice
    model: str
    input_tokens: int
    output_tokens: int  # includes thinking tokens


class Extractor(Protocol):
    def extract(self, text: str) -> ExtractionResult: ...


logger = logging.getLogger(__name__)

LLM_TIMEOUT_MS = 30_000  # per LLM call
RETRY_DELAYS = (1, 2, 4)  # seconds; up to 3 retries on transient errors


def _is_transient(e: Exception) -> bool:
    code = getattr(e, "code", None)
    return isinstance(code, int) and (code == 429 or 500 <= code < 600)


class GeminiExtractor:
    def __init__(self, api_key: str, model: str, client=None, sleep=time.sleep):
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self._client = client
        self.model = model
        self._sleep = sleep

    def _generate(self, text: str):
        from google.genai import types

        attempt = 0
        while True:
            try:
                return self._client.models.generate_content(
                    model=self.model,
                    contents=text,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0,
                        http_options=types.HttpOptions(timeout=LLM_TIMEOUT_MS),
                        response_mime_type="application/json",
                        response_schema=ExtractedInvoice,
                    ),
                )
            except Exception as e:
                if attempt >= len(RETRY_DELAYS) or not _is_transient(e):
                    raise
                logger.warning(
                    "LLM transient error (code %s), retry %d/%d in %ss",
                    getattr(e, "code", None), attempt + 1, len(RETRY_DELAYS), RETRY_DELAYS[attempt],
                )
                self._sleep(RETRY_DELAYS[attempt])
                attempt += 1

    def extract(self, text: str) -> ExtractionResult:
        from pydantic import ValidationError

        try:
            resp = self._generate(text)
            if not resp.text:
                raise ExtractionError("empty LLM response")
            invoice = ExtractedInvoice.model_validate_json(resp.text)
        except ExtractionError:
            raise
        except ValidationError as e:
            raise ExtractionError(f"LLM output does not match schema: {e}") from e
        except Exception as e:
            raise ExtractionError(f"LLM call failed: {e}") from e

        u = resp.usage_metadata
        return ExtractionResult(
            invoice=invoice,
            model=self.model,
            input_tokens=(u.prompt_token_count or 0) if u else 0,
            output_tokens=((u.candidates_token_count or 0) + (u.thoughts_token_count or 0)) if u else 0,
        )


class FakeExtractor:
    def __init__(self, invoice: ExtractedInvoice | None = None, error: Exception | None = None):
        self.invoice = invoice
        self.error = error
        self.calls: list[str] = []

    def extract(self, text: str) -> ExtractionResult:
        self.calls.append(text)
        if self.error:
            raise self.error
        return ExtractionResult(invoice=self.invoice, model="fake", input_tokens=100, output_tokens=50)
