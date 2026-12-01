from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class LineItem(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


class ExtractedInvoice(BaseModel):
    """What the LLM extracts. Also the structured-output schema."""

    supplier_name: str | None = None
    invoice_number: str | None = None
    invoice_date: str | None = Field(
        default=None, description="ISO YYYY-MM-DD, or null if not a valid date"
    )
    currency: str | None = None
    total: Decimal | None = None
    tax_amount: Decimal | None = None
    line_items: list[LineItem] = Field(default_factory=list)


class Usage(BaseModel):
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class InvoiceRecord(BaseModel):
    """API response: the stored record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    rejection_reason: str | None
    supplier_name: str | None
    invoice_number: str | None
    invoice_date: date | None
    currency: str | None
    total: Decimal | None
    tax_amount: Decimal | None
    line_items: list[LineItem]
    usage: Usage


class InvoiceRequest(BaseModel):
    text: str = Field(min_length=1)
