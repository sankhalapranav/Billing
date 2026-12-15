"""The 7-dimension status summary (Quotation/Filing/Documents/Delivery/
Invoice/Payment/Subsidy) plus financial summary for a filing -- a
read-only computed view over Quotation/Invoice/SchemeFile data, never a
new source of truth. filing_status is still exactly SchemeFile.status
(the scheme pipeline from status_pipeline.py); the other six are
genuinely independent of it and of each other.
"""
import io
from datetime import date

from app.db import SessionLocal
from app.models import Product, ProductCategory


def _fresh_product() -> dict:
    """A product nothing else in the suite touches -- this test's own DB
    is session-scoped and shared with every other test file, so reusing
    a seeded catalog product (as some callers do) risks picking up stock
    movements another test already made against it."""
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe").first()
        product = Product(
            category_id=category.id, size_spec="Filing Summary Test Pipe", unit="m", default_rate_paise=10000
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        return {"id": product.id, "unit": product.unit}
    finally:
        db.close()


def _verify_required_docs(client, farmer_id):
    required = client.get("/api/required-documents").json()
    for req in required:
        upload = client.post(
            f"/api/farmers/{farmer_id}/documents?doc_type={req['doc_type']}",
            files={"file": (f"{req['doc_type']}.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        ).json()
        client.post(f"/api/farmers/{farmer_id}/documents/{upload['id']}/verify", json={})


def _supplier(client):
    return client.post("/api/suppliers", json={"name": "Filing Summary Supplier"}).json()["id"]


def _purchase_stock(client, supplier_id, product_id, quantity, bill_no):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "bill_no": bill_no,
            "bill_date": date.today().isoformat(),
            "financial_year": "2026-27",
            "items": [{"product_id": product_id, "quantity": quantity, "rate_paise": 5000, "gst_pct": 0}],
            "component_quantities": {},
        },
    )


def _bare_scheme_file(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Summary Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    return farmer, sf


def test_brand_new_filing_has_nothing_started(client):
    _, sf = _bare_scheme_file(client, "9999900001")
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["quotation_status"] == "not_quoted"
    assert summary["filing_status"] == "being_prepared"
    assert summary["documents_status"] == "not_started"
    assert summary["delivery_status"] == "not_applicable"
    assert summary["invoice_status"] == "not_invoiced"
    assert summary["payment_status"] == "not_applicable"
    assert summary["subsidy_status"] == "not_claimed"
    assert summary["quotation_amount_paise"] is None
    assert summary["subsidy_pending_paise"] is None


def test_documents_status_progresses_independently_of_filing_status(client):
    """Uploading/verifying documents never touches SchemeFile.status --
    the two dimensions move on their own."""
    farmer, sf = _bare_scheme_file(client, "9999900002")
    doc = client.post(
        f"/api/farmers/{farmer['id']}/documents?doc_type=aadhaar",
        files={"file": ("aadhaar.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
    ).json()

    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["documents_status"] == "pending"  # uploaded, not all verified
    assert summary["filing_status"] == "being_prepared"  # untouched

    client.post(f"/api/farmers/{farmer['id']}/documents/{doc['id']}/reject", json={"reason": "blurry"})
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["documents_status"] == "rejected"


def test_full_workflow_updates_every_dimension(client):
    farmer, sf = _bare_scheme_file(client, "9999900003")
    _verify_required_docs(client, farmer["id"])

    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["documents_status"] == "verified"
    assert summary["quotation_status"] == "not_quoted"

    product = _fresh_product()
    supplier_id = _supplier(client)
    _purchase_stock(client, supplier_id, product["id"], 10, "FS-BILL-1")
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 10,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Test item",
                    "quantity": 10,
                    "unit": product["unit"],
                    "rate_paise": 10000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()

    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["quotation_status"] == "open"
    assert summary["quotation_amount_paise"] == quote["grand_total_paise"]
    assert summary["expected_subsidy_paise"] == quote["subsidy_paise"]
    assert summary["delivery_status"] == "not_started"
    assert summary["invoice_status"] == "not_invoiced"

    # Deliver part of it.
    recon = client.get(f"/api/delivery-challans/reconciliation?scheme_file_id={sf['id']}").json()
    line = recon[0]
    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [
                {
                    "quotation_item_id": line["quotation_item_id"],
                    "product_id": line["product_id"],
                    "description": line["description"],
                    "quantity": line["ordered"] / 2,
                    "unit": line["unit"],
                }
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["delivery_status"] == "partial"

    # Deliver the rest.
    recon = client.get(f"/api/delivery-challans/reconciliation?scheme_file_id={sf['id']}").json()
    line = recon[0]
    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [
                {
                    "quotation_item_id": line["quotation_item_id"],
                    "product_id": line["product_id"],
                    "description": line["description"],
                    "quantity": line["balance"],
                    "unit": line["unit"],
                }
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["delivery_status"] == "complete"

    # Invoice it and record a partial payment.
    client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["invoice_status"] == "invoiced"
    assert summary["payment_status"] == "unpaid"
    assert summary["tax_invoice_amount_paise"] == quote["grand_total_paise"]
    assert summary["farmer_balance_paise"] == quote["grand_total_paise"]

    invoices = client.get("/api/invoices").json()
    invoice = next(i for i in invoices if i["farmer_id"] == farmer["id"])
    half = invoice["balance_paise"] // 2
    client.post(f"/api/invoices/{invoice['id']}/payments", json={"amount_paise": half, "date": date.today().isoformat()})
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["payment_status"] == "partial"
    assert summary["farmer_payment_received_paise"] == half

    client.post(
        f"/api/invoices/{invoice['id']}/payments",
        json={"amount_paise": invoice["balance_paise"] - half, "date": date.today().isoformat()},
    )
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["payment_status"] == "paid"
    assert summary["farmer_balance_paise"] == 0

    # Subsidy claimed/received -- independent of everything above, and
    # advancing it goes through SchemeFile's own pipeline (status_pipeline.py),
    # which the filing_status dimension mirrors exactly.
    client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00042", "presanction_date": date.today().isoformat()},
    )
    client.post(f"/api/scheme-files/{sf['id']}/advance/tax_invoice_issued", json={})
    client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["subsidy_status"] == "not_claimed"
    assert summary["filing_status"] == "set_installed"

    client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={"amount_paise": 50000})
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["subsidy_status"] == "claimed"
    assert summary["subsidy_claimed_paise"] == 50000
    assert summary["subsidy_pending_paise"] is None  # not received yet, nothing to subtract from

    client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_received", json={"amount_paise": 48000})
    summary = client.get(f"/api/scheme-files/{sf['id']}/status-summary").json()
    assert summary["subsidy_status"] == "received"
    assert summary["subsidy_received_paise"] == 48000
    assert summary["subsidy_pending_paise"] == 2000


def test_status_summary_unknown_scheme_file_404(client):
    resp = client.get("/api/scheme-files/999999/status-summary")
    assert resp.status_code == 404


def test_subsidy_receivable_report_separates_claimed_and_received_by_scheme(client):
    """Brief §5.7's "separate farmer receivable from government subsidy
    receivable" -- GET /api/reports/subsidy-receivable."""
    from datetime import date

    farmer = client.post("/api/farmers", json={"name": "Subsidy Report Farmer", "mobile": "9555500099"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    today = date.today().isoformat()
    client.post(f"/api/scheme-files/{sf['id']}/presanction", data={"presanction_number": "PS/2026/SR1", "presanction_date": today})
    client.post(f"/api/scheme-files/{sf['id']}/advance/tax_invoice_issued", json={})
    client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={"amount_paise": 500000})
    client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_received", json={"amount_paise": 480000})

    resp = client.get("/api/reports/subsidy-receivable")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_claimed_paise"] >= 500000
    assert body["total_received_paise"] >= 480000
    assert body["total_pending_paise"] == body["total_claimed_paise"] - body["total_received_paise"]
    pocra_row = next(r for r in body["by_scheme"] if r["scheme_id"] == pocra["id"])
    assert pocra_row["claimed_paise"] >= 500000
    assert pocra_row["received_paise"] >= 480000
