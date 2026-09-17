"""Purchase Register (Annexure 5A), Sales Register (Annexure D) and Stock
Book arithmetic (app/services/ledger.py). Everything here is computed live
from Purchase/Invoice rows on every call -- nothing is cached -- so these
tests also prove that correcting an old bill reaches every later month's
balance automatically, per the rules the shop owner described:

- Purchase: a month's Total is its opening (the month before's Total) plus
  that month's own bills, so a nil month still carries a total forward.
- Sales: TOTAL SALES is a running year-to-date figure, not a monthly one,
  and starts at nil every April.
- Stock Book: never typed -- Balance = opening + purchases so far this
  year - sales so far this year, and it's the one place both registers
  must agree.
"""
import itertools

from app.db import SessionLocal
from app.models import Invoice, InvoiceItem, Product, ProductCategory

FY = "2099-00"
PREV_FY = "2098-99"

_product_seq = itertools.count(1)


def _farmer(client):
    return client.post("/api/farmers", json={"name": "Ledger Test Farmer", "mobile": "9000000000"}).json()["id"]


def _new_product() -> int:
    """A dedicated product per test, so purchases/sales posted by one test
    can never leak into another test's opening-balance/carry-forward math --
    the test DB is shared for the whole session (conftest.py)."""
    n = next(_product_seq)
    db = SessionLocal()
    try:
        category = ProductCategory(name=f"Ledger Test Category {n}", section="fixed_cost", sort_order=900 + n)
        db.add(category)
        db.flush()
        product = Product(category_id=category.id, size_spec=f"Ledger Test Item {n}", unit="No.", default_rate_paise=1000)
        db.add(product)
        db.commit()
        return product.id
    finally:
        db.close()


def _supplier(client):
    return client.post("/api/suppliers", json={"name": "Ledger Test Supplier"}).json()["id"]


def _purchase(client, supplier_id, product_id, bill_no, bill_date, qty, financial_year=FY):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "bill_no": bill_no,
            "bill_date": bill_date,
            "financial_year": financial_year,
            "items": [{"product_id": product_id, "quantity": qty, "rate_paise": 1000, "gst_pct": 12}],
        },
    ).json()


def _insert_invoice(farmer_id, date_str, invoice_number, product_id, qty, rate_paise=1000):
    db = SessionLocal()
    try:
        total = round(qty * rate_paise)
        invoice = Invoice(
            farmer_id=farmer_id,
            invoice_number=invoice_number,
            date=date_str,
            subtotal_paise=total,
            cgst_paise=0,
            sgst_paise=0,
            total_paise=total,
            paid_paise=0,
            balance_paise=total,
            status="unpaid",
        )
        db.add(invoice)
        db.flush()
        db.add(
            InvoiceItem(
                invoice_id=invoice.id,
                product_id=product_id,
                description="test item",
                quantity=qty,
                unit="No.",
                rate_paise=rate_paise,
                amount_paise=total,
            )
        )
        db.commit()
        return invoice.id
    finally:
        db.close()


def test_purchase_register_carries_opening_balance_month_to_month_and_marks_nil(client):
    supplier_id = _supplier(client)
    product_id = _new_product()

    client.put("/api/purchases/opening-balance", json={"product_id": product_id, "financial_year": FY, "quantity": 100})
    _purchase(client, supplier_id, product_id, "PB-1", "2099-04-10", 50)
    _purchase(client, supplier_id, product_id, "PB-2", "2099-06-05", 20)

    reg = client.get(f"/api/purchases/annexure-5a?financial_year={FY}").json()
    months = {m["name_en"]: m for m in reg["months"]}

    assert reg["opening_balances"][str(product_id)] == 100
    assert reg["opening_is_explicit"][str(product_id)] is True

    april = months["April"]
    assert april["opening"][str(product_id)] == 100
    assert april["receipts"][str(product_id)] == 50
    assert april["closing"][str(product_id)] == 150
    assert april["is_nil"] is False

    may = months["May"]
    assert may["is_nil"] is True
    assert may["opening"][str(product_id)] == 150  # carried from April's closing, nothing typed
    assert may["receipts"][str(product_id)] == 0
    assert may["closing"][str(product_id)] == 150  # nil month: still shows a total, unchanged

    june = months["June"]
    assert june["opening"][str(product_id)] == 150
    assert june["receipts"][str(product_id)] == 20
    assert june["closing"][str(product_id)] == 170

    assert reg["closing_balances"][str(product_id)] == 170


def test_correcting_an_earlier_bill_moves_every_later_balance(client):
    supplier_id = _supplier(client)
    product_id = _new_product()

    client.put("/api/purchases/opening-balance", json={"product_id": product_id, "financial_year": FY, "quantity": 0})
    p1 = _purchase(client, supplier_id, product_id, "PB-CORR-1", "2099-04-10", 50)
    _purchase(client, supplier_id, product_id, "PB-CORR-2", "2099-06-05", 20)

    before = client.get(f"/api/purchases/annexure-5a?financial_year={FY}").json()
    months_before = {m["name_en"]: m for m in before["months"]}
    assert months_before["June"]["closing"][str(product_id)] == 70

    # Correct April's bill from 50 to 80 units -- nothing re-typed downstream.
    db = SessionLocal()
    try:
        from app.models import PurchaseItem

        item = db.query(PurchaseItem).filter(PurchaseItem.purchase_id == p1["id"]).first()
        item.quantity = 80
        db.commit()
    finally:
        db.close()

    after = client.get(f"/api/purchases/annexure-5a?financial_year={FY}").json()
    months_after = {m["name_en"]: m for m in after["months"]}
    assert months_after["April"]["closing"][str(product_id)] == 80
    assert months_after["May"]["opening"][str(product_id)] == 80
    assert months_after["June"]["opening"][str(product_id)] == 80
    assert months_after["June"]["closing"][str(product_id)] == 100  # 80 + 20, moved automatically


def test_sales_register_total_is_cumulative_not_monthly_and_april_starts_nil(client):
    farmer_id = _farmer(client)
    product_id = _new_product()

    _insert_invoice(farmer_id, "2099-04-15", "LEDGER-INV-1", product_id, 10, rate_paise=100000)
    _insert_invoice(farmer_id, "2099-06-20", "LEDGER-INV-2", product_id, 5, rate_paise=100000)

    reg = client.get(f"/api/sales/annexure-d?financial_year={FY}").json()
    months = {m["name_en"]: m for m in reg["months"]}

    april = months["April"]
    assert april["brought_forward_amount_paise"] == 0  # a financial year's sales begin at nil
    assert april["sales_amount_paise"] == 1000000
    assert april["total_sales_amount_paise"] == 1000000  # TOTAL SALES == brought forward + this month

    may = months["May"]
    assert may["is_nil"] is True
    assert may["brought_forward_amount_paise"] == 1000000
    assert may["total_sales_amount_paise"] == 1000000  # everything sold this YEAR, not this month

    june = months["June"]
    assert june["brought_forward_amount_paise"] == 1000000
    assert june["sales_amount_paise"] == 500000
    assert june["total_sales_amount_paise"] == 1500000

    assert reg["grand_total_amount_paise"] == 1500000


def test_stock_book_is_fully_derived_and_reconciles_purchase_and_sales(client):
    supplier_id = _supplier(client)
    farmer_id = _farmer(client)
    product_id = _new_product()

    client.put("/api/purchases/opening-balance", json={"product_id": product_id, "financial_year": FY, "quantity": 200})
    _purchase(client, supplier_id, product_id, "PB-SB-1", "2099-04-01", 100)
    _insert_invoice(farmer_id, "2099-04-20", "LEDGER-INV-SB-1", product_id, 40)
    _purchase(client, supplier_id, product_id, "PB-SB-2", "2099-05-10", 30)
    _insert_invoice(farmer_id, "2099-06-01", "LEDGER-INV-SB-2", product_id, 25)

    book = client.get(f"/api/stock/book?financial_year={FY}").json()
    months = {m["name_en"]: m for m in book["months"]}

    assert book["opening_balances"][str(product_id)] == 200
    april = months["April"]
    assert april["goods_in"][str(product_id)] == 100
    assert april["goods_out"][str(product_id)] == 40
    assert april["balance"][str(product_id)] == 260  # 200 + 100 - 40

    may = months["May"]
    assert may["goods_in"][str(product_id)] == 30
    assert may["goods_out"][str(product_id)] == 0
    assert may["balance"][str(product_id)] == 290  # 260 + 30

    june = months["June"]
    assert june["goods_out"][str(product_id)] == 25
    assert june["balance"][str(product_id)] == 265  # 290 - 25

    assert book["closing_balances"][str(product_id)] == 265


def test_opening_balance_auto_carries_from_previous_financial_year_when_not_typed(client):
    supplier_id = _supplier(client)
    product_id = _new_product()

    # Previous FY: no explicit opening typed, just purchases -> closing = 45.
    _purchase(client, supplier_id, product_id, "PB-PREV-1", "2098-04-05", 45, financial_year=PREV_FY)

    prev_book = client.get(f"/api/stock/book?financial_year={PREV_FY}").json()
    assert prev_book["closing_balances"][str(product_id)] == 45

    # Confirmed directly, independent of whether this FY has any activity
    # for the product yet: opening should be carried automatically from
    # last year's own computed closing balance, nothing typed.
    ob = client.get(f"/api/purchases/opening-balance?product_id={product_id}&financial_year={FY}").json()
    assert ob["quantity"] == 45
    assert ob["is_explicit"] is False

    # Once this FY also has a bill for it, the register picks up the same
    # carried-forward opening and adds this year's receipts on top.
    _purchase(client, supplier_id, product_id, "PB-NEXT-1", "2099-04-05", 10, financial_year=FY)
    reg = client.get(f"/api/purchases/annexure-5a?financial_year={FY}").json()
    assert reg["opening_balances"][str(product_id)] == 45
    assert reg["opening_is_explicit"][str(product_id)] is False
    assert reg["months"][0]["closing"][str(product_id)] == 55
    assert ob["is_explicit"] is False
