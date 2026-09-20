"""Regression test for a real, previously-shipping bug found while
porting quotation numbering to the .NET backend: quotation/invoice
numbers, and the financial year a stock movement gets tagged with, were
stamped using `financial_year_label(datetime.now().year)` -- today's
plain calendar year, with no April cutoff. For a quotation created in
January-March, this gave the *next* financial year's label instead of
the correct current one (e.g. 2027-02-10 -> "2027-28" instead of the
correct "2026-27"). The correct, April-aware logic already existed
elsewhere in this same codebase (`ledger.py::current_financial_year`,
used for Scheme Settings defaults and register month tabs) -- just not
for quotation/invoice numbering or stock-movement FY tagging. Fixed by
routing those call sites through the same function instead of the
separate, buggy `numbering.py::financial_year_label`, which is now
removed entirely (dead code once nothing called it correctly).
"""
from datetime import date
from unittest.mock import patch


def _create_quotation(client, name, mobile, quote_date, product_id=None):
    farmer = client.post("/api/farmers", json={"name": name, "mobile": mobile}).json()
    items = [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 10000}]
    if product_id is not None:
        items[0]["product_id"] = product_id
    return client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": quote_date,
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 0,
            "items": items,
        },
    ).json()


def test_quotation_number_uses_the_correct_fy_in_january(client):
    """January 2027 is still financial year 2026-27, not 2027-28."""
    with patch("app.services.ledger.date") as mock_date:
        mock_date.today.return_value = date(2027, 1, 15)
        quote = _create_quotation(client, "FY Bug Jan Farmer", "9888800090", "2027-01-15")

    assert "/2026-27/" in quote["quotation_number"]
    assert "2027-28" not in quote["quotation_number"]


def test_quotation_number_uses_the_correct_fy_in_april(client):
    """Sanity check the other side of the cutoff: April 2027 really is 2027-28."""
    with patch("app.services.ledger.date") as mock_date:
        mock_date.today.return_value = date(2027, 4, 10)
        quote = _create_quotation(client, "FY Bug Apr Farmer", "9888800091", "2027-04-10")

    assert "/2027-28/" in quote["quotation_number"]


def test_invoice_number_and_stock_movement_use_the_correct_fy_in_february(client):
    categories = client.get("/api/products/categories").json()
    product = categories[0]["products"][0]

    with patch("app.services.ledger.date") as mock_date:
        mock_date.today.return_value = date(2027, 2, 20)
        quote = _create_quotation(client, "FY Bug Invoice Farmer", "9888800092", "2027-02-20", product["id"])
        converted = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()

        from app.db import SessionLocal
        from app.models import Invoice

        db = SessionLocal()
        try:
            invoice = db.get(Invoice, converted["invoice_id"])
            assert "/2026-27/" in invoice.invoice_number
            assert "2027-28" not in invoice.invoice_number

            from app.models import StockMovement

            movement = (
                db.query(StockMovement)
                .filter(StockMovement.reference_type == "invoice", StockMovement.reference_id == invoice.id)
                .first()
            )
            assert movement is not None
            assert movement.financial_year == "2026-27"
        finally:
            db.close()
