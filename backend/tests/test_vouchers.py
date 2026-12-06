"""Receipts & Vouchers register + the Cash Voucher quick-entry screen --
both are the same Voucher table, the reference app's own general-purpose
cash/bank entry for money that doesn't belong to a specific Invoice or
Purchase (a farmer's advance before any quotation exists, a shop
expense, a loan repayment).
"""


def test_create_receipt_voucher_gets_rv_number(client):
    resp = client.post(
        "/api/vouchers",
        json={
            "voucher_type": "receipt",
            "date": "2026-04-10",
            "party_type": "farmer",
            "party_name": "Test Farmer",
            "amount_paise": 500000,
            "payment_mode": "Cash",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["voucher_number"].startswith("RV/")
    assert body["amount_paise"] == 500000


def test_create_payment_voucher_gets_pv_number(client):
    resp = client.post(
        "/api/vouchers",
        json={
            "voucher_type": "payment",
            "date": "2026-04-10",
            "party_type": "other",
            "party_name": "Shop Rent",
            "amount_paise": 150000,
            "payment_mode": "Bank",
            "reference_no": "CHQ1234",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["voucher_number"].startswith("PV/")


def test_zero_amount_rejected(client):
    resp = client.post(
        "/api/vouchers",
        json={"voucher_type": "receipt", "date": "2026-04-10", "party_name": "X", "amount_paise": 0},
    )
    assert resp.status_code == 400


def test_list_filters_by_type_and_search(client):
    client.post(
        "/api/vouchers",
        json={"voucher_type": "receipt", "date": "2026-04-10", "party_name": "Filter Test Farmer", "amount_paise": 1000},
    )
    client.post(
        "/api/vouchers",
        json={"voucher_type": "payment", "date": "2026-04-10", "party_name": "Filter Test Supplier", "amount_paise": 2000},
    )

    receipts = client.get("/api/vouchers?voucher_type=receipt").json()
    assert all(v["voucher_type"] == "receipt" for v in receipts)

    searched = client.get("/api/vouchers?search=Filter Test Supplier").json()
    assert len(searched) == 1
    assert searched[0]["party_name"] == "Filter Test Supplier"


def test_print_voucher_renders(client):
    created = client.post(
        "/api/vouchers",
        json={"voucher_type": "receipt", "date": "2026-04-10", "party_name": "Print Test", "amount_paise": 25000},
    ).json()
    resp = client.get(f"/api/vouchers/{created['id']}/print")
    assert resp.status_code == 200
    assert "Print Test" in resp.text
    assert created["voucher_number"] in resp.text
