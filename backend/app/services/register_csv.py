"""CSV export/import for the Purchase Register (Annexure 5A), Sales
Register (Annexure D) and Stock Book. Export reuses the exact same
`app/services/ledger.py` figures the on-screen registers and
`register_print.py`'s PDF views already compute, so a CSV can never
disagree with what's rendered.

Only Purchase is importable, and only at the category-quantity level the
register itself tracks (bill_no/bill_date/BIS category quantities) --
never priced items or stock movements. A CSV of historical Annexure 5(A)
data has no honest per-line rate to invent; the priced "Add Bill" form
(which does drive real stock movements) is still the only way to record
those. Sales/Stock aren't importable at all: an invoice is generated
through the real quotation -> convert-to-invoice flow (numbering, GST,
stock-out), and Stock is a live-computed balance, never something typed
in directly.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from app.services.bis_categories import BIS_CATEGORY_CODES


def _csv_string(fieldnames: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def render_purchase_register_csv(reg: dict, supplier_names_by_purchase_id: dict[int, str]) -> str:
    codes = [c["code"] for c in reg["categories"]]
    fieldnames = ["bill_no", "bill_date", "supplier"] + codes
    rows = []
    for m in reg["months"]:
        for b in m["bills"]:
            row = {
                "bill_no": b["bill_no"],
                "bill_date": b["bill_date"],
                "supplier": supplier_names_by_purchase_id.get(b["id"], ""),
            }
            row.update({code: b["quantities"].get(code, 0) for code in codes})
            rows.append(row)
    return _csv_string(fieldnames, rows)


def render_sales_register_csv(reg: dict) -> str:
    codes = [c["code"] for c in reg["categories"]]
    fieldnames = [
        "invoice_number",
        "bill_date",
        "farmer_name",
        "village",
        "taluka",
        "area_ha",
        "bill_amount_rupees",
    ] + codes
    rows = []
    for m in reg["months"]:
        for r in m["rows"]:
            row = {
                "invoice_number": r["invoice_number"],
                "bill_date": r["bill_date"],
                "farmer_name": r["farmer_name"],
                "village": r["village_en"],
                "taluka": r["taluka_en"],
                "area_ha": r["area_ha"] if r["area_ha"] is not None else "",
                "bill_amount_rupees": r["bill_amount_paise"] / 100,
            }
            row.update({code: r["quantities"].get(code, 0) for code in codes})
            rows.append(row)
    return _csv_string(fieldnames, rows)


def render_stock_register_csv(reg: dict) -> str:
    codes = [c["code"] for c in reg["categories"]]
    fieldnames = ["balance"] + codes
    rows = [
        {"balance": "Opening balance", **{c: reg["opening_balances"].get(c, 0) for c in codes}},
        {"balance": "Closing balance", **{c: reg["closing_balances"].get(c, 0) for c in codes}},
    ]
    return _csv_string(fieldnames, rows)


@dataclass
class ParsedPurchaseRow:
    row_number: int
    bill_no: str
    bill_date: str
    quantities: dict[str, float]


class PurchaseCsvError(ValueError):
    """A malformed import file -- the message is safe to show directly to
    the operator (which row, what's wrong), never a raw traceback."""


def parse_purchase_import_csv(content: str) -> list[ParsedPurchaseRow]:
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames or "bill_no" not in reader.fieldnames or "bill_date" not in reader.fieldnames:
        raise PurchaseCsvError(
            "CSV must have 'bill_no' and 'bill_date' columns (optionally any of: " + ", ".join(BIS_CATEGORY_CODES) + ")"
        )
    rows: list[ParsedPurchaseRow] = []
    for line_no, raw in enumerate(reader, start=2):  # header is line 1
        bill_no = (raw.get("bill_no") or "").strip()
        bill_date = (raw.get("bill_date") or "").strip()
        if not bill_no or not bill_date:
            raise PurchaseCsvError(f"Row {line_no}: bill_no and bill_date are both required")
        quantities: dict[str, float] = {}
        for code in BIS_CATEGORY_CODES:
            cell = (raw.get(code) or "").strip()
            if not cell:
                continue
            try:
                qty = float(cell)
            except ValueError:
                raise PurchaseCsvError(f"Row {line_no}: '{code}' must be a number, got '{cell}'")
            if qty:
                quantities[code] = qty
        rows.append(ParsedPurchaseRow(row_number=line_no, bill_no=bill_no, bill_date=bill_date, quantities=quantities))
    return rows
