from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from app.config import get_settings
from app.db import Invoice, init_db, make_engine, make_session_factory
from app.extractor import ExtractionError, Extractor, GeminiExtractor
from app.pricing import cost_usd
from app.schemas import InvoiceRecord, InvoiceRequest, LineItem, Usage
from app.validation import validate


def _to_record(row: Invoice) -> InvoiceRecord:
    return InvoiceRecord(
        id=row.id,
        status=row.status,
        rejection_reason=row.rejection_reason,
        supplier_name=row.supplier_name,
        invoice_number=row.invoice_number,
        invoice_date=row.invoice_date,
        currency=row.currency,
        total=row.total,
        tax_amount=row.tax_amount,
        line_items=[LineItem.model_validate(i) for i in row.line_items],
        usage=Usage(
            model=row.model,
            input_tokens=row.input_tokens,
            output_tokens=row.output_tokens,
            cost_usd=float(row.cost_usd),
        ),
    )


def _q(x: Decimal | None) -> Decimal | None:
    return None if x is None else x.quantize(Decimal("0.01"))


def _parse_date(s: str | None):
    from datetime import date

    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def create_app(extractor: Extractor | None = None, session_factory=None) -> FastAPI:
    state: dict = {"engine": None}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal extractor, session_factory
        if session_factory is None:
            settings = get_settings()
            state["engine"] = make_engine(settings.database_url)
            init_db(state["engine"])
            session_factory = make_session_factory(state["engine"])
            if extractor is None:
                if not settings.gemini_api_key:
                    raise RuntimeError("GEMINI_API_KEY is not set (put it in .env)")
                extractor = GeminiExtractor(settings.gemini_api_key, settings.llm_model)
        yield

    app = FastAPI(title="Invoice intake", lifespan=lifespan)

    @app.get("/health")
    def health():
        try:
            with session_factory() as s:
                s.execute(text("SELECT 1"))
        except Exception:
            raise HTTPException(503, "database unreachable")
        return {"status": "ok"}

    @app.post("/invoices", response_model=InvoiceRecord, status_code=201)
    def create_invoice(req: InvoiceRequest):
        try:
            result = extractor.extract(req.text)
        except ExtractionError as e:
            raise HTTPException(502, str(e))
        inv = result.invoice
        reasons = validate(inv)
        cost = cost_usd(result.model, result.input_tokens, result.output_tokens)
        row = Invoice(
            status="rejected" if reasons else "accepted",
            rejection_reason="; ".join(reasons) or None,
            supplier_name=inv.supplier_name,
            invoice_number=inv.invoice_number,
            invoice_date=_parse_date(inv.invoice_date),
            currency=inv.currency[:3] if inv.currency else None,
            total=_q(inv.total),
            tax_amount=_q(inv.tax_amount),
            line_items=[li.model_dump(mode="json") for li in inv.line_items],
            raw_text=req.text,
            model=result.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_usd=Decimal(str(round(cost, 6))),
        )
        with session_factory() as s:
            s.add(row)
            s.commit()
            return _to_record(row)

    @app.get("/invoices/{invoice_id}", response_model=InvoiceRecord)
    def get_invoice(invoice_id: uuid.UUID):
        with session_factory() as s:
            row = s.get(Invoice, invoice_id)
            if row is None:
                raise HTTPException(404, "invoice not found")
            return _to_record(row)

    return app


app = create_app()
