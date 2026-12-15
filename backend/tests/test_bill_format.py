"""Bill Format -- custom footer terms and an optional bank-details block
on every printed Tax Invoice, configured once via PUT /api/settings and
reused everywhere (separate from QuotationSettings.terms_text, which
only applies to quotations).
"""
import itertools

from app.db import SessionLocal
from app.models import Farmer, Invoice

_seq = itertools.count(1)


def _farmer(client):
    n = next(_seq)
    return client.post("/api/farmers", json={"name": f"Bill Format Farmer {n}", "mobile": f"95000{n:05d}"}).json()["id"]


def _insert_invoice(farmer_id):
    db = SessionLocal()
    try:
        invoice = Invoice(
            business_id=db.get(Farmer, farmer_id).business_id,
            farmer_id=farmer_id,
            invoice_number=f"BF-TEST-{next(_seq)}",
            date="2026-08-15",
            subtotal_paise=100000,
            total_paise=100000,
            balance_paise=100000,
            status="unpaid",
        )
        db.add(invoice)
        db.commit()
        return invoice.id
    finally:
        db.close()


def test_bill_terms_appear_on_printed_invoice(client):
    client.put("/api/settings", json={"bill_terms": "Goods once sold will not be taken back."})
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id)

    resp = client.get(f"/api/invoices/{invoice_id}/print")
    assert resp.status_code == 200
    assert "Goods once sold will not be taken back." in resp.text


def test_bank_details_hidden_until_enabled(client):
    client.put("/api/settings", json={"show_bank_details": False, "bank_name": "Hidden Bank"})
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id)

    resp = client.get(f"/api/invoices/{invoice_id}/print")
    assert "Hidden Bank" not in resp.text


def test_bank_details_shown_when_enabled(client):
    client.put(
        "/api/settings",
        json={
            "show_bank_details": True,
            "bank_name": "Shop Bank",
            "bank_account_number": "1234567890",
            "bank_ifsc": "SHOP0001234",
        },
    )
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id)

    resp = client.get(f"/api/invoices/{invoice_id}/print")
    assert "Shop Bank" in resp.text
    assert "1234567890" in resp.text
    assert "SHOP0001234" in resp.text


def test_settings_roundtrip_bill_format_fields(client):
    client.put(
        "/api/settings",
        json={"bill_terms": "Custom terms here", "show_bank_details": True, "bank_name": "RT Bank"},
    )
    settings = client.get("/api/settings").json()
    assert settings["bill_terms"] == "Custom terms here"
    assert settings["show_bank_details"] is True
    assert settings["bank_name"] == "RT Bank"
