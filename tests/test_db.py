from datetime import date
from decimal import Decimal

from app.db import Invoice


def test_roundtrip(session_factory):
    items = [{"description": "a", "quantity": "2", "unit_price": "1.10", "amount": "2.20"}]
    with session_factory() as s:
        inv = Invoice(
            status="accepted", supplier_name="S", invoice_number="1", invoice_date=date(2026, 1, 2),
            currency="USD", total=Decimal("2.20"), tax_amount=Decimal("0.00"), line_items=items,
            raw_text="raw", model="m", input_tokens=1, output_tokens=2, cost_usd=Decimal("0.000123"),
        )
        s.add(inv)
        s.commit()
        id_ = inv.id
    with session_factory() as s:
        got = s.get(Invoice, id_)
        assert got.line_items == items
        assert got.total == Decimal("2.20")
        assert got.cost_usd == Decimal("0.000123")
        assert got.invoice_date == date(2026, 1, 2)
        assert got.created_at is not None
