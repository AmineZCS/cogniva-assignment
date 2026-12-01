from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.schemas import ExtractedInvoice

CENT = Decimal("0.01")

# Date is handled by V2 (null and unparseable are indistinguishable once extracted).
REQUIRED = [
    ("supplier_name", "supplier name"),
    ("invoice_number", "invoice number"),
    ("currency", "currency"),
    ("total", "total"),
]


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _valid_date(s: str | None) -> bool:
    if not s:
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def validate(extracted: ExtractedInvoice) -> list[str]:
    reasons: list[str] = []

    # V1
    for attr, label in REQUIRED:
        v = getattr(extracted, attr)
        if v is None or (isinstance(v, str) and not v.strip()):
            reasons.append(f"Required field missing: {label}.")

    # V2 (also covers a missing date)
    if not _valid_date(extracted.invoice_date):
        reasons.append("Invoice date is not a valid date.")

    # V3
    if extracted.total is not None:
        line_sum = sum((_q(li.amount) for li in extracted.line_items), Decimal("0"))
        computed = _q(line_sum + _q(extracted.tax_amount or Decimal("0")))
        total = _q(extracted.total)
        if computed != total:
            reasons.append(
                f"Line items plus tax ({computed}) do not add up to the stated total ({total})."
            )

    return reasons
