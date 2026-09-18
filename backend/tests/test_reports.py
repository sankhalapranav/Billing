"""Reports: date-range filtering (sales/purchase/quotations, the three
report types with a real per-record date) and the browser Print-to-PDF
view every report on the page now has (same pattern as
papers.py/register_print.py -- never a server-side PDF library).
"""
from app.db import SessionLocal
from app.models import Invoice


def _farmer(client, name="Reports Test Farmer", mobile="9666600001"):
    return client.post("/api/farmers", json={"name": name, "mobile": mobile}).json()["id"]


def _supplier(client):
    return client.post("/api/suppliers", json={"name": "Reports Test Supplier"}).json()["id"]


def _product_id(client):
    categories = client.get("/api/products/categories").json()
    for cat in categories:
        if cat["products"]:
            return cat["products"][0]["id"]
    raise AssertionError("seed data has no products at all")


def _purchase(client, supplier_id, product_id, bill_no, bill_date):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "bill_no": bill_no,
            "bill_date": bill_date,
            "financial_year": "2099-00",
            "items": [{"product_id": product_id, "quantity": 2, "rate_paise": 5000, "gst_pct": 0}],
        },
    ).json()


def _quotation(client, farmer_id, date):
    return client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer_id,
            "date": date,
            "items": [{"description": "Test item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    ).json()


def _invoice_from_quotation(client, quotation_id, override_date):
    resp = client.post(f"/api/quotations/{quotation_id}/convert-to-invoice").json()
    invoice_id = resp["invoice_id"]
    # POST /invoices always stamps `date` as today (there's no way to
    # backdate one through the API, by design -- a real invoice's date is
    # when it was actually issued) -- reach into the DB directly to set a
    # controlled test date, the same way test_ledger.py sets up its own
    # cross-month fixtures.
    db = SessionLocal()
    try:
        invoice = db.get(Invoice, invoice_id)
        invoice.date = override_date
        db.commit()
    finally:
        db.close()
    return invoice_id


def test_purchase_report_date_range_filters_correctly(client):
    supplier_id = _supplier(client)
    product_id = _product_id(client)
    _purchase(client, supplier_id, product_id, "RPT-IN-1", "2030-01-10")
    _purchase(client, supplier_id, product_id, "RPT-IN-2", "2030-02-15")
    _purchase(client, supplier_id, product_id, "RPT-IN-3", "2030-03-20")

    in_range = client.get("/api/reports/purchase?date_from=2030-02-01&date_to=2030-02-28").json()
    bill_nos = {r["bill_no"] for r in in_range}
    assert bill_nos == {"RPT-IN-2"}

    all_of_it = client.get("/api/reports/purchase?date_from=2030-01-10&date_to=2030-03-20").json()
    assert {"RPT-IN-1", "RPT-IN-2", "RPT-IN-3"} <= {r["bill_no"] for r in all_of_it}

    # Enriched with a real supplier name, not just a raw id.
    assert all(r["supplier_name"] == "Reports Test Supplier" for r in in_range)


def test_quotations_report_date_range_filters_correctly(client):
    farmer_id = _farmer(client, name="Quote Range Farmer", mobile="9666600002")
    _quotation(client, farmer_id, "2031-05-01")
    _quotation(client, farmer_id, "2031-06-15")

    in_range = client.get("/api/reports/quotations?date_from=2031-06-01&date_to=2031-06-30").json()
    dates = {r["date"] for r in in_range}
    assert dates == {"2031-06-15"}


def test_sales_report_date_range_filters_correctly(client):
    farmer_id = _farmer(client, name="Sales Range Farmer", mobile="9666600003")
    q1 = _quotation(client, farmer_id, "2031-01-01")
    q2 = _quotation(client, farmer_id, "2031-01-02")
    _invoice_from_quotation(client, q1["id"], "2031-07-01")
    _invoice_from_quotation(client, q2["id"], "2031-08-01")

    in_range = client.get("/api/reports/sales?date_from=2031-07-01&date_to=2031-07-31").json()
    dates = {r["date"] for r in in_range}
    assert dates == {"2031-07-01"}
    assert all(r["farmer_name"] == "Sales Range Farmer" for r in in_range)


def test_purchase_report_print_view_respects_date_range(client):
    supplier_id = _supplier(client)
    product_id = _product_id(client)
    _purchase(client, supplier_id, product_id, "RPT-PRINT-1", "2032-01-10")
    _purchase(client, supplier_id, product_id, "RPT-PRINT-2", "2032-04-10")

    resp = client.get("/api/reports/purchase?format=print&date_from=2032-01-01&date_to=2032-01-31")
    assert resp.status_code == 200
    assert "RPT-PRINT-1" in resp.text
    assert "RPT-PRINT-2" not in resp.text
    assert "2032-01-01 to 2032-01-31" in resp.text


def test_sales_and_quotations_and_farmers_and_stock_print_views_render(client):
    for path in ("sales", "purchase", "quotations", "farmers", "stock"):
        resp = client.get(f"/api/reports/{path}?format=print")
        assert resp.status_code == 200, path
        assert "<table" in resp.text, path


def test_report_print_view_shows_no_records_message_when_empty(client):
    resp = client.get("/api/reports/purchase?format=print&date_from=2099-01-01&date_to=2099-01-02")
    assert resp.status_code == 200
    assert "No records for this range" in resp.text
