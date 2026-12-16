"""Company Account -- the reference app's own running account per
supplier/dealer, mirroring the Farmer Account aging ledger but for the
purchase side: purchases (debit) against payments made (Voucher rows)
and debit notes raised against their purchases (both credit).
"""
import itertools

from conftest import create_manufacturing_company

_seq = itertools.count(1)


def _supplier(client):
    n = next(_seq)
    return client.post("/api/suppliers", json={"name": f"Account Test Supplier {n}"}).json()


def _company(client):
    n = next(_seq)
    return create_manufacturing_company(f"Account Test Co {n}")["id"]


def _purchase(client, supplier_id, company_id, bill_no, total_rupees):
    resp = client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "manufacturing_company_id": company_id,
            "bill_no": bill_no,
            "bill_date": "2026-04-10",
            "financial_year": "2026-27",
            "items": [
                {
                    "product_id": _product(client),
                    "quantity": 1,
                    "rate_paise": total_rupees * 100,
                    "gst_pct": 0,
                }
            ],
            "component_quantities": {},
        },
    ).json()
    return resp


def _product(client):
    from app.db import SessionLocal
    from app.models import Product, ProductCategory

    db = SessionLocal()
    try:
        category = db.query(ProductCategory).first()
        n = next(_seq)
        product = Product(category_id=category.id, size_spec=f"Account Test Item {n}", unit="No.", default_rate_paise=1000)
        db.add(product)
        db.commit()
        return product.id
    finally:
        db.close()


def test_account_summary_balance_before_any_payment(client):
    supplier = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier["id"], company_id, "BILL-1", 1000)

    summary = client.get("/api/suppliers/account-summary").json()
    row = next(r for r in summary if r["supplier_id"] == supplier["id"])
    assert row["total_purchased_paise"] > 0
    assert row["total_paid_paise"] == 0
    assert row["balance_paise"] == row["total_purchased_paise"]


def test_payment_voucher_reduces_supplier_balance(client):
    supplier = _supplier(client)
    company_id = _company(client)
    purchase = _purchase(client, supplier["id"], company_id, "BILL-2", 1000)
    purchased = purchase["total_paise"]

    client.post(
        "/api/vouchers",
        json={
            "voucher_type": "payment",
            "date": "2026-04-15",
            "party_type": "supplier",
            "party_id": supplier["id"],
            "party_name": supplier["name"],
            "amount_paise": 20000,
            "payment_mode": "Bank Transfer",
        },
    )

    summary = client.get("/api/suppliers/account-summary").json()
    row = next(r for r in summary if r["supplier_id"] == supplier["id"])
    assert row["total_paid_paise"] == 20000
    assert row["balance_paise"] == purchased - 20000


def test_debit_note_against_purchase_reduces_supplier_balance(client):
    supplier = _supplier(client)
    company_id = _company(client)
    purchase = _purchase(client, supplier["id"], company_id, "BILL-3", 1000)
    purchased = purchase["total_paise"]

    client.post(
        "/api/credit-debit-notes",
        json={
            "note_type": "debit",
            "date": "2026-04-16",
            "purchase_id": purchase["id"],
            "party_name": supplier["name"],
            "reason": "Damaged goods",
            "items": [{"description": "Damaged item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    )

    summary = client.get("/api/suppliers/account-summary").json()
    row = next(r for r in summary if r["supplier_id"] == supplier["id"])
    assert row["total_debit_notes_paise"] == 10000
    assert row["balance_paise"] == purchased - 10000


def test_account_ledger_entries_sorted_with_running_balance(client):
    supplier = _supplier(client)
    company_id = _company(client)
    purchase = _purchase(client, supplier["id"], company_id, "BILL-4", 1000)
    purchased = purchase["total_paise"]

    client.post(
        "/api/vouchers",
        json={
            "voucher_type": "payment",
            "date": "2026-04-20",
            "party_type": "supplier",
            "party_id": supplier["id"],
            "party_name": supplier["name"],
            "amount_paise": 30000,
        },
    )

    ledger = client.get(f"/api/suppliers/{supplier['id']}/account").json()
    assert ledger["supplier_name"] == supplier["name"]
    assert len(ledger["entries"]) == 2
    assert ledger["entries"][0]["type"] == "purchase"
    assert ledger["entries"][1]["type"] == "payment"
    assert ledger["entries"][-1]["balance_paise"] == purchased - 30000
