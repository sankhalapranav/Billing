"""File Expense and Amount Deposited by Farmer -- two fields the
reference recording's own Quotation screen has that this app's Quotation
didn't yet: a one-time paperwork charge added on top of what the farmer
owes (not GST-taxed), and a running record of what the farmer has
actually paid so far. See TEST_REPORT.md for the full writeup.
"""
from app.services.quotation_engine import LineItem, compute_totals


def test_file_expense_is_added_after_subsidy_not_taxed():
    items = [LineItem(quantity=10, rate_paise=10000)]  # 1,00,000 paise subtotal
    totals = compute_totals(items, cgst_pct=2.5, sgst_pct=2.5, subsidy_pct=80, file_expense_paise=50000)
    assert totals.subtotal_paise == 100000
    assert totals.cgst_paise == 2500
    assert totals.sgst_paise == 2500
    assert totals.grand_total_paise == 105000
    assert totals.subsidy_paise == 84000  # 80% of the tax-inclusive total
    # farmer_payable = grand_total - subsidy + file_expense, file_expense
    # is never itself taxed or discounted by the subsidy.
    assert totals.farmer_payable_paise == 105000 - 84000 + 50000


def test_file_expense_defaults_to_zero_and_is_backward_compatible():
    items = [LineItem(quantity=1, rate_paise=100000)]
    totals = compute_totals(items, cgst_pct=0, sgst_pct=0, subsidy_pct=0)
    assert totals.farmer_payable_paise == totals.grand_total_paise


def test_quotation_create_and_fetch_round_trip_file_expense_and_deposit(client):
    farmer = client.post("/api/farmers", json={"name": "Deposit Test Farmer", "mobile": "9888800099"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-20",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "file_expense_paise": 50000,
            "amount_deposited_paise": 20000,
            "items": [{"description": "Test item", "quantity": 1, "unit": "No.", "rate_paise": 100000}],
        },
    ).json()

    assert quote["file_expense_paise"] == 50000
    assert quote["amount_deposited_paise"] == 20000
    # subtotal 1,00,000 + 2.5% + 2.5% = 1,05,000; no subsidy; + file expense
    assert quote["grand_total_paise"] == 105000
    assert quote["farmer_payable_paise"] == 105000 + 50000

    fetched = client.get(f"/api/quotations/{quote['id']}").json()
    assert fetched["file_expense_paise"] == 50000
    assert fetched["amount_deposited_paise"] == 20000


def test_quotation_update_can_change_file_expense_and_recomputes(client):
    farmer = client.post("/api/farmers", json={"name": "Update Deposit Farmer", "mobile": "9888800098"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-20",
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 0,
            "items": [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    ).json()
    assert quote["farmer_payable_paise"] == 10000

    updated = client.put(
        f"/api/quotations/{quote['id']}",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-20",
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 0,
            "file_expense_paise": 30000,
            "amount_deposited_paise": 5000,
            "items": [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    ).json()
    assert updated["farmer_payable_paise"] == 40000
    assert updated["amount_deposited_paise"] == 5000


def test_print_view_shows_file_expense_deposit_and_balance_when_set(client):
    farmer = client.post("/api/farmers", json={"name": "Print Deposit Farmer", "mobile": "9888800097"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-20",
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 0,
            "file_expense_paise": 30000,
            "amount_deposited_paise": 5000,
            "items": [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    ).json()
    printed = client.get(f"/api/quotations/{quote['id']}/print").text
    assert "File Expense" in printed
    assert "Deposited by Farmer" in printed
    assert "Balance Due" in printed
    assert "400.00" in printed  # farmer payable = 100 + 300 file expense


def test_print_view_omits_file_expense_and_deposit_rows_when_zero(client):
    farmer = client.post("/api/farmers", json={"name": "No Deposit Farmer", "mobile": "9888800096"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-20",
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 0,
            "items": [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 10000}],
        },
    ).json()
    printed = client.get(f"/api/quotations/{quote['id']}/print").text
    assert "File Expense" not in printed
    assert "Deposited by Farmer" not in printed
    assert "Balance Due" not in printed
