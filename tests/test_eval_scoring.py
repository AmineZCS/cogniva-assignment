from scripts.run_eval import score_invoice

EXP = {
    "supplier_name": "ACME", "invoice_number": "1", "invoice_date": "2026-01-01", "currency": "USD",
    "total": 10.5, "tax_amount": None, "status": "accepted",
    "line_items": [{"description": "a", "quantity": 1, "unit_price": 10.5, "amount": 10.5}],
}


def got(**kw):
    g = {
        "supplier_name": "ACME", "invoice_number": "1", "invoice_date": "2026-01-01", "currency": "USD",
        "total": "10.50", "tax_amount": None, "status": "accepted",
        "line_items": [{"description": "a", "quantity": "1.00", "unit_price": "10.5", "amount": "10.50"}],
    }
    g.update(kw)
    return g


def test_exact_and_number_formatting():
    assert all(score_invoice(EXP, got()).values())


def test_null_vs_null_and_null_mismatch():
    assert score_invoice(EXP, got())["tax_amount"] is True
    assert score_invoice(EXP, got(tax_amount="0.00"))["tax_amount"] is False


def test_string_whitespace_trim():
    assert score_invoice(EXP, got(supplier_name=" ACME "))["supplier_name"] is True
    assert score_invoice(EXP, got(supplier_name="Acme"))["supplier_name"] is False


def test_line_item_count_mismatch():
    assert score_invoice(EXP, got(line_items=[]))["line_items"] is False


def test_line_item_field_mismatch():
    li = [{"description": "a", "quantity": "1", "unit_price": "10.5", "amount": "9.99"}]
    assert score_invoice(EXP, got(line_items=li))["line_items"] is False


def test_date():
    assert score_invoice(EXP, got(invoice_date="2026-01-02"))["invoice_date"] is False
