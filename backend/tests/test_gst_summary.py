"""GST Summary -- output GST (from Invoices, already split CGST/SGST at
creation) against input GST / ITC (from PurchaseItem, which only stores
a combined gst_pct per line, so split evenly here the same way Invoice/
Quotation already assume an equal intra-state split). Nothing here is
cached: everything is computed live from the same Invoice/Purchase rows
the Sales and Purchase registers already use.
"""
import itertools

from app.db import SessionLocal
from app.models import Farmer, Invoice

_seq = itertools.count(1)


def _farmer(client):
    n = next(_seq)
    return client.post("/api/farmers", json={"name": f"GST Test Farmer {n}", "mobile": f"93000{n:05d}"}).json()["id"]


def _insert_invoice(farmer_id, date_str, subtotal_rupees, cgst_rupees, sgst_rupees):
    db = SessionLocal()
    try:
        subtotal = subtotal_rupees * 100
        cgst = cgst_rupees * 100
        sgst = sgst_rupees * 100
        invoice = Invoice(
            business_id=db.get(Farmer, farmer_id).business_id,
            farmer_id=farmer_id,
            invoice_number=f"GST-TEST-{next(_seq)}",
            date=date_str,
            subtotal_paise=subtotal,
            cgst_paise=cgst,
            sgst_paise=sgst,
            total_paise=subtotal + cgst + sgst,
            balance_paise=subtotal + cgst + sgst,
            status="unpaid",
        )
        db.add(invoice)
        db.commit()
        return invoice.id
    finally:
        db.close()


def _supplier(client):
    n = next(_seq)
    return client.post("/api/suppliers", json={"name": f"GST Test Supplier {n}"}).json()["id"]


def _product(client):
    from app.models import Product, ProductCategory

    db = SessionLocal()
    try:
        category = db.query(ProductCategory).first()
        n = next(_seq)
        product = Product(category_id=category.id, size_spec=f"GST Test Item {n}", unit="No.", default_rate_paise=1000)
        db.add(product)
        db.commit()
        return product.id
    finally:
        db.close()


def _purchase(client, supplier_id, bill_date, taxable_rupees, gst_pct):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "bill_no": f"GST-BILL-{next(_seq)}",
            "bill_date": bill_date,
            "financial_year": "2026-27",
            "items": [{"product_id": _product(client), "quantity": 1, "rate_paise": taxable_rupees * 100, "gst_pct": gst_pct}],
            "component_quantities": {},
        },
    ).json()


def test_output_gst_matches_invoice_totals(client):
    farmer_id = _farmer(client)
    _insert_invoice(farmer_id, "2026-05-01", subtotal_rupees=1000, cgst_rupees=25, sgst_rupees=25)

    summary = client.get("/api/reports/gst-summary?date_from=2026-05-01&date_to=2026-05-31").json()
    assert summary["output"]["cgst_paise"] == 2500
    assert summary["output"]["sgst_paise"] == 2500
    assert summary["output"]["total_gst_paise"] == 5000
    assert summary["output"]["invoice_count"] == 1


def test_input_gst_split_evenly_from_purchase_items(client):
    supplier_id = _supplier(client)
    _purchase(client, supplier_id, "2026-05-05", taxable_rupees=1000, gst_pct=18)

    summary = client.get("/api/reports/gst-summary?date_from=2026-05-01&date_to=2026-05-31").json()
    # 1000 * 18% = 180 total GST, split 90/90
    assert summary["input"]["cgst_paise"] == 9000
    assert summary["input"]["sgst_paise"] == 9000
    assert summary["input"]["total_gst_paise"] == 18000
    assert summary["input"]["purchase_count"] == 1


def test_net_payable_is_output_minus_input(client):
    farmer_id = _farmer(client)
    _insert_invoice(farmer_id, "2026-06-01", subtotal_rupees=2000, cgst_rupees=50, sgst_rupees=50)
    supplier_id = _supplier(client)
    _purchase(client, supplier_id, "2026-06-05", taxable_rupees=1000, gst_pct=10)

    summary = client.get("/api/reports/gst-summary?date_from=2026-06-01&date_to=2026-06-30").json()
    assert summary["net_payable_paise"] == summary["output"]["total_gst_paise"] - summary["input"]["total_gst_paise"]


def test_date_range_excludes_outside_entries(client):
    farmer_id = _farmer(client)
    _insert_invoice(farmer_id, "2026-01-15", subtotal_rupees=500, cgst_rupees=10, sgst_rupees=10)

    summary = client.get("/api/reports/gst-summary?date_from=2026-02-01&date_to=2026-02-28").json()
    assert summary["output"]["invoice_count"] == 0
    assert summary["output"]["total_gst_paise"] == 0
