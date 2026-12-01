import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import Invoice
from app.extractor import ExtractionError, FakeExtractor
from app.main import create_app
from app.schemas import ExtractedInvoice, LineItem


def good(**kw):
    base = dict(
        supplier_name="ACME", invoice_number="1", invoice_date="2026-01-31", currency="USD",
        total=Decimal("110.00"), tax_amount=Decimal("10.00"),
        line_items=[LineItem(description="x", quantity=Decimal("1"), unit_price=Decimal("100"), amount=Decimal("100"))],
    )
    base.update(kw)
    return ExtractedInvoice(**base)


def client(session_factory, extractor):
    return TestClient(create_app(extractor=extractor, session_factory=session_factory))


def count(session_factory):
    with session_factory() as s:
        return s.scalar(select(func.count()).select_from(Invoice))


def test_accepted(session_factory):
    r = client(session_factory, FakeExtractor(good())).post("/invoices", json={"text": "invoice"})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "accepted"
    assert body["rejection_reason"] is None
    assert body["total"] == "110.00"
    assert body["line_items"][0]["amount"] == "100"
    assert body["usage"]["model"] == "fake"
    assert count(session_factory) == 1


def test_rejected_total_mismatch(session_factory):
    r = client(session_factory, FakeExtractor(good(total=Decimal("999.00")))).post("/invoices", json={"text": "x"})
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "rejected"
    assert "999.00" in body["rejection_reason"]
    assert body["total"] == "999.00"  # values kept as written
    assert count(session_factory) == 1


def test_rejected_stores_raw_text(session_factory):
    c = client(session_factory, FakeExtractor(good(invoice_number=None)))
    r = c.post("/invoices", json={"text": "my raw text"})
    assert r.json()["status"] == "rejected"
    with session_factory() as s:
        assert s.get(Invoice, uuid.UUID(r.json()["id"])).raw_text == "my raw text"


@pytest.mark.parametrize("payload", [{"text": ""}, {}, {"text": None}])
def test_empty_text_422(session_factory, payload):
    ext = FakeExtractor(good())
    r = client(session_factory, ext).post("/invoices", json=payload)
    assert r.status_code == 422
    assert ext.calls == []


def test_extractor_error_502(session_factory):
    r = client(session_factory, FakeExtractor(error=ExtractionError("boom"))).post("/invoices", json={"text": "x"})
    assert r.status_code == 502
    assert count(session_factory) == 0


def test_get_and_404(session_factory):
    c = client(session_factory, FakeExtractor(good()))
    created = c.post("/invoices", json={"text": "x"}).json()
    got = c.get(f"/invoices/{created['id']}")
    assert got.status_code == 200
    assert got.json() == created
    assert c.get(f"/invoices/{uuid.uuid4()}").status_code == 404


def test_health(session_factory):
    assert client(session_factory, FakeExtractor(good())).get("/health").status_code == 200
