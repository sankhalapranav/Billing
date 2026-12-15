"""Payment recording (POST /api/invoices/{id}/payments) and the
per-farmer aging ledger (GET /api/farmers/ledger) -- the reference
app's own शेतकरी खाते screen. Invoice.paid_paise/balance_paise were
real, tracked columns before this but nothing ever updated them after
creation; record_payment is the only place that happens now.
"""
import itertools
from datetime import date, timedelta

from app.db import SessionLocal
from app.models import Invoice

_seq = itertools.count(1)


def _farmer(client, name="Ledger Test Farmer"):
    n = next(_seq)
    return client.post("/api/farmers", json={"name": f"{name} {n}", "mobile": f"90000{n:05d}"}).json()["id"]


def _insert_invoice(farmer_id: int, date_str: str, total_rupees: int) -> int:
    # Written directly to the DB (not through the API), so -- now that
    # Invoice is tenant-scoped -- it must be stamped with the same
    # business_id the farmer above actually has, or GET /api/farmers/ledger
    # (correctly scoped to the active business) would never find it.
    db = SessionLocal()
    try:
        from app.models import Farmer

        farmer = db.get(Farmer, farmer_id)
        total = total_rupees * 100
        invoice = Invoice(
            farmer_id=farmer_id,
            business_id=farmer.business_id,
            invoice_number=f"LEDGER-TEST-{next(_seq)}",
            date=date_str,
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


def test_record_payment_updates_paid_and_balance_and_status(client):
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id, date.today().isoformat(), total_rupees=1000)

    resp = client.post(f"/api/invoices/{invoice_id}/payments", json={"amount_paise": 40000, "date": date.today().isoformat()})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["paid_paise"] == 40000
    assert body["balance_paise"] == 60000
    assert body["status"] == "partial"

    full = client.post(f"/api/invoices/{invoice_id}/payments", json={"amount_paise": 60000, "date": date.today().isoformat()})
    assert full.json()["status"] == "paid"
    assert full.json()["balance_paise"] == 0


def test_payment_exceeding_balance_is_rejected(client):
    farmer_id = _farmer(client)
    invoice_id = _insert_invoice(farmer_id, date.today().isoformat(), total_rupees=500)
    resp = client.post(f"/api/invoices/{invoice_id}/payments", json={"amount_paise": 100000, "date": date.today().isoformat()})
    assert resp.status_code == 400


def test_ledger_buckets_by_days_since_last_activity(client):
    farmer_id = _farmer(client, name="Aging Farmer")
    old_date = (date.today() - timedelta(days=90)).isoformat()
    invoice_id = _insert_invoice(farmer_id, old_date, total_rupees=2000)

    rows = client.get("/api/farmers/ledger").json()
    row = next(r for r in rows if r["farmer_id"] == farmer_id)
    assert row["total_billed_paise"] == 200000
    assert row["balance_paise"] == 200000
    assert row["bucket_61_plus_paise"] == 200000
    assert row["bucket_0_30_paise"] == 0
    assert row["bucket_31_60_paise"] == 0

    # A payment today ages the (now-partial) balance off today's date,
    # not the original 90-day-old invoice date.
    client.post(f"/api/invoices/{invoice_id}/payments", json={"amount_paise": 150000, "date": date.today().isoformat()})
    rows_after = client.get("/api/farmers/ledger").json()
    row_after = next(r for r in rows_after if r["farmer_id"] == farmer_id)
    assert row_after["received_paise"] == 150000
    assert row_after["balance_paise"] == 50000
    assert row_after["bucket_0_30_paise"] == 50000
    assert row_after["bucket_61_plus_paise"] == 0
