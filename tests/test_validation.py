import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.schemas import ExtractedInvoice, LineItem
from app.validation import validate

EXPECTED = json.loads((Path(__file__).parent.parent / "samples" / "expected.json").read_text())


def li(amount, qty="1"):
    return LineItem(description="x", quantity=Decimal(qty), unit_price=Decimal(str(amount)), amount=Decimal(str(amount)))


def inv(**kw):
    base = dict(
        supplier_name="ACME",
        invoice_number="1",
        invoice_date="2026-01-31",
        currency="USD",
        total=Decimal("110.00"),
        tax_amount=Decimal("10.00"),
        line_items=[li("100.00")],
    )
    base.update(kw)
    return ExtractedInvoice(**base)


def test_valid_passes():
    assert validate(inv()) == []


@pytest.mark.parametrize("field", ["supplier_name", "invoice_number", "currency", "total"])
def test_v1_missing_field(field):
    reasons = validate(inv(**{field: None}))
    assert any(r.startswith("Required field missing") and field.replace("_", " ") in r for r in reasons)


def test_v1_blank_string_counts_as_missing():
    assert any("invoice number" in r for r in validate(inv(invoice_number="  ")))


def test_v2_invalid_date_format():
    assert "Invoice date is not a valid date." in validate(inv(invoice_date="2026-02-30"))


def test_v2_null_date_is_invalid_date():
    assert validate(inv(invoice_date=None)) == ["Invoice date is not a valid date."]


def test_v3_mismatch():
    reasons = validate(inv(total=Decimal("111.00")))
    assert reasons == ["Line items plus tax (110.00) do not add up to the stated total (111.00)."]


def test_v3_missing_tax_is_zero():
    assert validate(inv(tax_amount=None, total=Decimal("100.00"))) == []


def test_v3_skipped_when_total_missing():
    reasons = validate(inv(total=None))
    assert not any("do not add up" in r for r in reasons)


def test_multiple_failures():
    reasons = validate(inv(supplier_name=None, invoice_date="bad", total=Decimal("1.00")))
    assert len(reasons) == 3


def test_negative_discount():
    i = inv(line_items=[li("100.00"), li("-20.00")], total=Decimal("90.00"))
    assert validate(i) == []


def test_decimal_rounding_two_places():
    i = inv(line_items=[li("0.1"), li("0.2")], tax_amount=None, total=Decimal("0.30"))
    assert validate(i) == []


@pytest.mark.parametrize("entry", EXPECTED, ids=lambda e: e["file"])
def test_ground_truth_status(entry):
    reasons = validate(ExtractedInvoice.model_validate(entry))
    assert ("rejected" if reasons else "accepted") == entry["status"]
