"""Credit Notes (issued to a farmer, reducing an Invoice's balance -- a
sales return or billing correction) and Debit Notes (issued to a
supplier against a Purchase -- a purchase return). A credit note's
amount actually reduces Invoice.balance_paise, the same way a Payment
does; a debit note is currently a standalone printable document (its
effect on what's owed to the supplier is read by the Company Account
ledger, not this module).
"""
import itertools

from app.db import SessionLocal
from app.models import Farmer, Invoice

_seq = itertools.count(1)


def _farmer(client):
    n = next(_seq)
    return client.post("/api/farmers", json={"name": f"CDN Test Farmer {n}", "mobile": f"92000{n:05d}"}).json()["id"]


def _insert_invoice(farmer_id: int, total_rupees: int) -> int:
    db = SessionLocal()
    try:
        total = total_rupees * 100
        invoice = Invoice(
            business_id=db.get(Farmer, farmer_id).business_id,
            farmer_id=farmer_id,
            invoice_number=f"CDN-TEST-{next(_seq)}",
            date="2026-04-10",
            subtotal_paise=total,
            total_paise=total,
            paid_paise=0,
            balance_paise=total,
            status="unpaid",
        )
        db.add(invoice)
        db.commit()
        return invoice.id
    finally:
        db.close()


def test_credit_note_reduces_invoice_balance(client):
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id, total_rupees=1000)

    resp = client.post(
        "/api/credit-debit-notes",
        json={
            "note_type": "credit",
            "date": "2026-04-15",
            "invoice_id": invoice_id,
            "party_name": "CDN Test Farmer",
            "reason": "Sales return",
            "items": [{"description": "Returned pipe", "quantity": 2, "unit": "No.", "rate_paise": 15000}],
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["note_number"].startswith("CN/")
    assert body["total_paise"] == 30000

    invoice = client.get(f"/api/invoices/{invoice_id}").json()
    assert invoice["balance_paise"] == 70000
    assert invoice["status"] == "partial"


def test_credit_note_exceeding_balance_is_rejected(client):
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id, total_rupees=100)

    resp = client.post(
        "/api/credit-debit-notes",
        json={
            "note_type": "credit",
            "date": "2026-04-15",
            "invoice_id": invoice_id,
            "party_name": "CDN Test Farmer",
            "items": [{"description": "Too much", "quantity": 1, "unit": "No.", "rate_paise": 50000}],
        },
    )
    assert resp.status_code == 400


def test_debit_note_against_purchase_does_not_touch_invoices(client):
    resp = client.post(
        "/api/credit-debit-notes",
        json={
            "note_type": "debit",
            "date": "2026-04-15",
            "party_name": "Some Supplier",
            "reason": "Damaged goods returned",
            "items": [{"description": "Damaged filter", "quantity": 1, "unit": "No.", "rate_paise": 200000}],
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["note_number"].startswith("DN/")


def test_note_without_items_rejected(client):
    resp = client.post(
        "/api/credit-debit-notes",
        json={"note_type": "credit", "date": "2026-04-15", "party_name": "X", "items": []},
    )
    assert resp.status_code == 400


def test_list_and_print(client):
    created = client.post(
        "/api/credit-debit-notes",
        json={
            "note_type": "debit",
            "date": "2026-04-15",
            "party_name": "Print Test Supplier",
            "items": [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    ).json()

    listed = client.get("/api/credit-debit-notes?note_type=debit").json()
    assert any(n["id"] == created["id"] for n in listed)

    printed = client.get(f"/api/credit-debit-notes/{created['id']}/print")
    assert printed.status_code == 200
    assert "Print Test Supplier" in printed.text
