"""Purchase Register (Annexure 5A), Sales Register (Annexure D) and Stock
Book arithmetic (app/services/ledger.py), matching the reference "DRIP"
application's own three screens: one authorised company's micro-irrigation
component trail at a time, tracked in the nine fixed BIS categories
(app/services/bis_categories.py). Everything here is computed live from
Purchase/Invoice rows on every call -- nothing is cached -- so these tests
also prove that correcting an old bill reaches every later month's balance
automatically, per the rules the shop owner described:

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
from app.models import Invoice, InvoiceItem, ManufacturingCompany, Product, ProductCategory, SchemeFile
from conftest import create_manufacturing_company

FY = "2099-00"
PREV_FY = "2098-99"

_seq = itertools.count(1)


def _farmer(client):
    return client.post("/api/farmers", json={"name": "Ledger Test Farmer", "mobile": "9000000000"}).json()["id"]


def _company(client) -> int:
    n = next(_seq)
    return create_manufacturing_company(f"Ledger Test Co {n}", gstin=f"27GST{n}")["id"]


def _supplier(client):
    return client.post("/api/suppliers", json={"name": "Ledger Test Supplier"}).json()["id"]


def _product_mapped_to(category_code: str) -> int:
    """A dedicated product tied to a real catalog category that maps to
    the given BIS component code (see app/seed.py's component_category
    mapping) -- 'pvc_pipe' -> the seeded "Pipe" category, etc."""
    name_by_code = {"pvc_pipe": "Pipe", "lateral": "Lateral", "filter": "Filter"}
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name=name_by_code[category_code]).first()
        n = next(_seq)
        product = Product(category_id=category.id, size_spec=f"Ledger Test Item {n}", unit="No.", default_rate_paise=1000)
        db.add(product)
        db.commit()
        return product.id
    finally:
        db.close()


def _purchase(client, supplier_id, company_id, bill_no, bill_date, category_quantities, financial_year=FY):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "manufacturing_company_id": company_id,
            "bill_no": bill_no,
            "bill_date": bill_date,
            "financial_year": financial_year,
            "items": [],
            "component_quantities": category_quantities,
        },
    ).json()


def _scheme_file_for_company(client, farmer_id, company_id) -> int:
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer_id, "scheme_id": pocra["id"]},
    ).json()
    db = SessionLocal()
    try:
        row = db.get(SchemeFile, sf["id"])
        row.manufacturing_company_id = company_id
        db.commit()
    finally:
        db.close()
    return sf["id"]


def _insert_invoice(farmer_id, scheme_file_id, date_str, invoice_number, product_id, qty, rate_paise=1000):
    db = SessionLocal()
    try:
        total = round(qty * rate_paise)
        invoice = Invoice(
            business_id=db.get(SchemeFile, scheme_file_id).business_id,
            farmer_id=farmer_id,
            scheme_file_id=scheme_file_id,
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
    company_id = _company(client)

    client.put(
        "/api/purchases/opening-balance",
        json={"company_id": company_id, "financial_year": FY, "quantities": {"pvc_pipe": 100}},
    )
    _purchase(client, supplier_id, company_id, "PB-1", "2099-04-10", {"pvc_pipe": 50})
    _purchase(client, supplier_id, company_id, "PB-2", "2099-06-05", {"pvc_pipe": 20})

    reg = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={FY}").json()
    months = {m["name_en"]: m for m in reg["months"]}

    assert reg["opening_balances"]["pvc_pipe"] == 100
    assert reg["opening_is_explicit"] is True

    april = months["April"]
    assert april["opening"]["pvc_pipe"] == 100
    assert april["receipts"]["pvc_pipe"] == 50
    assert april["closing"]["pvc_pipe"] == 150
    assert april["is_nil"] is False
    assert "one figure of the year" in april["carry_forward_text"]

    may = months["May"]
    assert may["is_nil"] is True
    assert may["opening"]["pvc_pipe"] == 150  # carried from April's closing, nothing typed
    assert may["receipts"]["pvc_pipe"] == 0
    assert may["closing"]["pvc_pipe"] == 150  # nil month: still shows a total, unchanged
    assert "April closing" in may["carry_forward_text"] and "150" in may["carry_forward_text"]

    june = months["June"]
    assert june["opening"]["pvc_pipe"] == 150
    assert june["receipts"]["pvc_pipe"] == 20
    assert june["closing"]["pvc_pipe"] == 170

    assert reg["closing_balances"]["pvc_pipe"] == 170


def test_correcting_an_earlier_bill_moves_every_later_balance(client):
    supplier_id = _supplier(client)
    company_id = _company(client)

    p1 = _purchase(client, supplier_id, company_id, "PB-CORR-1", "2099-04-10", {"lateral": 50})
    _purchase(client, supplier_id, company_id, "PB-CORR-2", "2099-06-05", {"lateral": 20})

    before = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={FY}").json()
    months_before = {m["name_en"]: m for m in before["months"]}
    assert months_before["June"]["closing"]["lateral"] == 70

    # Correct April's bill from 50 to 80 units -- nothing re-typed downstream.
    db = SessionLocal()
    try:
        from app.models import PurchaseComponentItem

        item = db.query(PurchaseComponentItem).filter(PurchaseComponentItem.purchase_id == p1["id"]).first()
        item.quantity = 80
        db.commit()
    finally:
        db.close()

    after = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={FY}").json()
    months_after = {m["name_en"]: m for m in after["months"]}
    assert months_after["April"]["closing"]["lateral"] == 80
    assert months_after["May"]["opening"]["lateral"] == 80
    assert months_after["June"]["opening"]["lateral"] == 80
    assert months_after["June"]["closing"]["lateral"] == 100  # 80 + 20, moved automatically


def test_sales_register_total_is_cumulative_not_monthly_and_april_starts_nil(client):
    farmer_id = _farmer(client)
    company_id = _company(client)
    scheme_file_id = _scheme_file_for_company(client, farmer_id, company_id)
    product_id = _product_mapped_to("lateral")

    _insert_invoice(farmer_id, scheme_file_id, "2099-04-15", "LEDGER-INV-1", product_id, 10, rate_paise=100000)
    _insert_invoice(farmer_id, scheme_file_id, "2099-06-20", "LEDGER-INV-2", product_id, 5, rate_paise=100000)

    reg = client.get(f"/api/sales/annexure-d?company_id={company_id}&financial_year={FY}").json()
    months = {m["name_en"]: m for m in reg["months"]}

    april = months["April"]
    assert april["brought_forward_amount_paise"] == 0  # a financial year's sales begin at nil
    assert april["sales_amount_paise"] == 1000000
    assert april["total_sales_amount_paise"] == 1000000  # TOTAL SALES == brought forward + this month
    assert april["sales_qty"]["lateral"] == 10

    may = months["May"]
    assert may["is_nil"] is True
    assert may["brought_forward_amount_paise"] == 1000000
    assert may["total_sales_amount_paise"] == 1000000  # everything sold this YEAR, not this month

    june = months["June"]
    assert june["brought_forward_amount_paise"] == 1000000
    assert june["sales_amount_paise"] == 500000
    assert june["total_sales_amount_paise"] == 1500000
    assert june["total_sales_qty"]["lateral"] == 15

    assert reg["grand_total_amount_paise"] == 1500000


def test_stock_book_is_fully_derived_and_reconciles_purchase_and_sales(client):
    supplier_id = _supplier(client)
    farmer_id = _farmer(client)
    company_id = _company(client)
    scheme_file_id = _scheme_file_for_company(client, farmer_id, company_id)
    product_id = _product_mapped_to("filter")

    client.put(
        "/api/purchases/opening-balance",
        json={"company_id": company_id, "financial_year": FY, "quantities": {"filter": 200}},
    )
    _purchase(client, supplier_id, company_id, "PB-SB-1", "2099-04-01", {"filter": 100})
    _insert_invoice(farmer_id, scheme_file_id, "2099-04-20", "LEDGER-INV-SB-1", product_id, 40)
    _purchase(client, supplier_id, company_id, "PB-SB-2", "2099-05-10", {"filter": 30})
    _insert_invoice(farmer_id, scheme_file_id, "2099-06-01", "LEDGER-INV-SB-2", product_id, 25)

    book = client.get(f"/api/stock/book?company_id={company_id}&financial_year={FY}").json()

    assert book["opening_balances"]["filter"] == 200
    # goods in = 100 + 30 = 130; goods out = 40 + 25 = 65
    assert book["closing_balances"]["filter"] == 200 + 130 - 65

    purchase_bill_nos = {b["bill_no"] for b in book["purchase_bills"]}
    assert purchase_bill_nos == {"PB-SB-1", "PB-SB-2"}
    sale_invoice_nos = {b["invoice_number"] for b in book["sales_bills"]}
    assert sale_invoice_nos == {"LEDGER-INV-SB-1", "LEDGER-INV-SB-2"}


def test_carry_forward_text_reads_nothing_for_a_truly_nil_month(client):
    company_id = _company(client)
    reg = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={FY}").json()
    months = {m["name_en"]: m for m in reg["months"]}
    assert "nothing" in months["May"]["carry_forward_text"]


def test_stock_book_merges_the_three_sprinkler_columns_into_one(client):
    company_id = _company(client)
    client.put(
        "/api/purchases/opening-balance",
        json={
            "company_id": company_id,
            "financial_year": FY,
            "quantities": {"sprinkler_pipe_1": 5, "sprinkler_pipe_2": 7, "rotating_nozzle": 3},
        },
    )
    book = client.get(f"/api/stock/book?company_id={company_id}&financial_year={FY}").json()
    codes = {c["code"] for c in book["categories"]}
    assert "sprinkler_set" in codes
    assert not {"sprinkler_pipe_1", "sprinkler_pipe_2", "rotating_nozzle"} & codes
    assert book["opening_balances"]["sprinkler_set"] == 15  # 5 + 7 + 3


def test_opening_balance_auto_carries_from_previous_financial_year_when_not_typed(client):
    supplier_id = _supplier(client)
    company_id = _company(client)

    # Previous FY: no explicit opening typed, just a purchase -> closing = 45.
    _purchase(client, supplier_id, company_id, "PB-PREV-1", "2098-04-05", {"dripper": 45}, financial_year=PREV_FY)

    prev_book = client.get(f"/api/stock/book?company_id={company_id}&financial_year={PREV_FY}").json()
    assert prev_book["closing_balances"]["dripper"] == 45

    # Confirmed directly, independent of whether this FY has any activity
    # yet: opening should be carried automatically from last year's own
    # computed closing balance, nothing typed.
    ob = client.get(f"/api/purchases/opening-balance?company_id={company_id}&financial_year={FY}").json()
    assert ob["quantities"]["dripper"] == 45
    assert ob["is_explicit"] is False

    # Once this FY also has a bill, the register picks up the same
    # carried-forward opening and adds this year's receipts on top.
    _purchase(client, supplier_id, company_id, "PB-NEXT-1", "2099-04-05", {"dripper": 10}, financial_year=FY)
    reg = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={FY}").json()
    assert reg["opening_balances"]["dripper"] == 45
    assert reg["opening_is_explicit"] is False
    assert reg["months"][0]["closing"]["dripper"] == 55


def test_purchase_register_print_renders_the_same_figures_as_the_screen(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier_id, company_id, "PB-PRINT-1", "2099-05-01", {"dripper": 12})

    printed = client.get(f"/api/purchases/annexure-5a/print?company_id={company_id}&financial_year={FY}")
    assert printed.status_code == 200
    assert "परिशिष्ट ५ (अ)" in printed.text
    assert "PB-PRINT-1" in printed.text
    assert "12" in printed.text


def test_sales_register_print_renders(client):
    farmer_id = _farmer(client)
    company_id = _company(client)
    product_id = _product_mapped_to("filter")
    scheme_file_id = _scheme_file_for_company(client, farmer_id, company_id)
    _insert_invoice(farmer_id, scheme_file_id, "2099-05-10", "INV-PRINT-1", product_id, 3)

    printed = client.get(f"/api/sales/annexure-d/print?company_id={company_id}&financial_year={FY}")
    assert printed.status_code == 200
    assert "परिशिष्ट ड" in printed.text
    assert "INV-PRINT-1" in printed.text


def test_stock_book_print_renders(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier_id, company_id, "PB-STOCK-PRINT", "2099-05-01", {"dripper": 20})

    printed = client.get(f"/api/stock/book/print?company_id={company_id}&financial_year={FY}")
    assert printed.status_code == 200
    assert "साठा नोंदवही" in printed.text
    assert "PB-STOCK-PRINT" in printed.text
