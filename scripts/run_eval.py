"""Run sample invoices through the running API and score against samples/expected.json."""
from __future__ import annotations

import json
import os
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

FIELDS = ["supplier_name", "invoice_number", "invoice_date", "currency", "total", "tax_amount", "line_items", "status"]
STRING_FIELDS = {"supplier_name", "invoice_number", "currency", "status"}
NUMBER_FIELDS = {"total", "tax_amount"}


def _dec(x) -> Decimal | None:
    if x is None:
        return None
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _str(x) -> str | None:
    return None if x is None else str(x).strip()


def _items_equal(exp: list, got: list) -> bool:
    if len(exp) != len(got):
        return False
    for e, g in zip(exp, got):
        if _str(e["description"]) != _str(g.get("description")):
            return False
        for k in ("quantity", "unit_price", "amount"):
            if _dec(e[k]) != _dec(g.get(k)):
                return False
    return True


def score_invoice(expected: dict, got: dict) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for f in FIELDS:
        e, g = expected.get(f), got.get(f)
        if f in STRING_FIELDS:
            out[f] = _str(e) == _str(g)
        elif f in NUMBER_FIELDS:
            out[f] = _dec(e) == _dec(g)
        elif f == "invoice_date":
            out[f] = e == g
        else:
            out[f] = _items_equal(e or [], g or [])
    return out


def main() -> int:
    import httpx

    root = Path(os.environ.get("SAMPLES_DIR", Path(__file__).resolve().parent.parent / "samples"))
    base = os.environ.get("API_URL", "http://api:8000")
    expected = json.loads((root / "expected.json").read_text())

    rows = []
    for exp in expected:
        text = (root / "invoices" / exp["file"]).read_text()
        try:
            r = httpx.post(f"{base}/invoices", json={"text": text}, timeout=300)
        except httpx.HTTPError as e:
            print(f"{exp['file']}: {type(e).__name__}: {e}", file=sys.stderr)
            rows.append((exp, None, None))
            continue
        if r.status_code != 201:
            print(f"{exp['file']}: HTTP {r.status_code} {r.text}", file=sys.stderr)
            rows.append((exp, None, None))
            continue
        got = r.json()
        rows.append((exp, got, score_invoice(exp, got)))

    n = len(rows)
    lines = ["## Accuracy per field", "", "| field | correct |", "|---|---|"]
    for f in FIELDS:
        c = sum(1 for _, _, s in rows if s and s[f])
        lines.append(f"| {f} | {c} / {n} |")

    lines += ["", "## Mismatches", ""]
    any_mm = False
    for exp, got, s in rows:
        if s is None:
            lines.append(f"- {exp['file']}: request failed")
            any_mm = True
            continue
        for f in FIELDS:
            if not s[f]:
                any_mm = True
                lines.append(f"- {exp['file']} `{f}`: expected `{json.dumps(exp.get(f))}`, got `{json.dumps(got.get(f))}`")
    if not any_mm:
        lines.append("None.")

    lines += ["", "## Rejected invoices", ""]
    rej = [(e, g) for e, g, _ in rows if g and g["status"] == "rejected"]
    lines += [f"- {e['file']}: {g['rejection_reason']}" for e, g in rej] or ["None."]

    lines += ["", "## Cost per document (list-price equivalent, USD)", "", "| file | input | output | cost |", "|---|---|---|---|"]
    costs = []
    for exp, got, _ in rows:
        if got:
            u = got["usage"]
            costs.append(u["cost_usd"])
            lines.append(f"| {exp['file']} | {u['input_tokens']} | {u['output_tokens']} | ${u['cost_usd']:.6f} |")
    if costs:
        lines.append(f"| **average** | | | **${sum(costs) / len(costs):.6f}** |")
        lines.append(f"| **total** | | | **${sum(costs):.6f}** |")

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
