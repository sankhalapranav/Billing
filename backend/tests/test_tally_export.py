"""Tally Export -- a Tally-importable <ENVELOPE> XML of Sales vouchers
(from Invoices), Purchase vouchers (from Purchases) and Receipt/Payment
vouchers (from the Voucher table), each with balanced ledger entries.
"""
import itertools
from xml.etree import ElementTree

from app.db import SessionLocal
from app.models import Farmer, Invoice, Product, ProductCategory, Purchase, PurchaseItem, Supplier

_seq = itertools.count(1)


def _farmer(client):
    n = next(_seq)
    return client.post("/api/farmers", json={"name": f"Tally Test Farmer {n}", "mobile": f"94000{n:05d}"}).json()["id"]


def _insert_invoice(farmer_id, date_str):
    db = SessionLocal()
    try:
        invoice = Invoice(
            business_id=db.get(Farmer, farmer_id).business_id,
            farmer_id=farmer_id,
            invoice_number=f"TALLY-TEST-{next(_seq)}",
            date=date_str,
            subtotal_paise=100000,
            cgst_paise=2500,
            sgst_paise=2500,
            total_paise=105000,
            balance_paise=105000,
            status="unpaid",
        )
        db.add(invoice)
        db.commit()
        return invoice.id
    finally:
        db.close()


def _voucher_by_number(root, number: str):
    for v in root.findall(".//VOUCHER"):
        if v.find("VOUCHERNUMBER").text == number:
            return v
    raise AssertionError(f"No VOUCHER with number {number!r} in export")


def test_tally_export_is_valid_xml_with_sales_voucher(client):
    farmer_id = _farmer(client)
    invoice_number = f"TALLY-TEST-{next(_seq)}"
    db = SessionLocal()
    try:
        invoice = Invoice(
            business_id=db.get(Farmer, farmer_id).business_id,
            farmer_id=farmer_id, invoice_number=invoice_number, date="2026-07-01",
            subtotal_paise=100000, cgst_paise=2500, sgst_paise=2500,
            total_paise=105000, balance_paise=105000, status="unpaid",
        )
        db.add(invoice)
        db.commit()
    finally:
        db.close()

    resp = client.get("/api/reports/tally-export?date_from=2026-07-01&date_to=2026-07-31")
    assert resp.status_code == 200
    assert "xml" in resp.headers["content-type"]

    root = ElementTree.fromstring(resp.text)
    voucher = _voucher_by_number(root, invoice_number)
    assert voucher.attrib["VCHTYPE"] == "Sales"
    ledger_entries = voucher.findall("ALLLEDGERENTRIES.LIST")
    assert len(ledger_entries) == 4  # party + sales account + CGST + SGST
    amounts = [float(e.find("AMOUNT").text) for e in ledger_entries]
    assert abs(sum(amounts)) < 0.01  # debit/credit must balance to zero


def test_tally_export_includes_purchase_and_voucher_entries(client):
    business_id = int(client.headers["X-Business-Id"])
    db = SessionLocal()
    try:
        supplier = Supplier(business_id=business_id, name="Tally Test Supplier")
        db.add(supplier)
        db.commit()
        db.refresh(supplier)
        category = db.query(ProductCategory).filter_by(business_id=business_id).first()
        product = Product(
            business_id=business_id, category_id=category.id, size_spec="Tally Test Item", unit="No.", default_rate_paise=1000
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        purchase = Purchase(
            business_id=business_id,
            supplier_id=supplier.id, bill_no="TALLY-BILL-1", bill_date="2026-07-05",
            financial_year="2026-27", total_paise=118000,
        )
        db.add(purchase)
        db.commit()
        db.refresh(purchase)
        db.add(PurchaseItem(purchase_id=purchase.id, product_id=product.id, quantity=1, rate_paise=100000, gst_pct=18, amount_paise=100000))
        db.commit()
    finally:
        db.close()

    created_voucher = client.post(
        "/api/vouchers",
        json={"voucher_type": "receipt", "date": "2026-07-10", "party_name": "Tally Voucher Party", "amount_paise": 50000, "payment_mode": "Cash"},
    ).json()

    resp = client.get("/api/reports/tally-export?date_from=2026-07-01&date_to=2026-07-31")
    root = ElementTree.fromstring(resp.text)

    purchase_voucher = _voucher_by_number(root, "TALLY-BILL-1")
    assert purchase_voucher.attrib["VCHTYPE"] == "Purchase"
    amounts = [float(e.find("AMOUNT").text) for e in purchase_voucher.findall("ALLLEDGERENTRIES.LIST")]
    assert abs(sum(amounts)) < 0.01

    receipt_voucher = _voucher_by_number(root, created_voucher["voucher_number"])
    assert receipt_voucher.attrib["VCHTYPE"] == "Receipt"
    r_amounts = [float(e.find("AMOUNT").text) for e in receipt_voucher.findall("ALLLEDGERENTRIES.LIST")]
    assert abs(sum(r_amounts)) < 0.01


def test_tally_export_falls_back_to_default_company_name(client):
    # Settings.shop_name starts ("" until the owner fills it in, per
    # app/seed.py) or may have been set by another test sharing this
    # session's DB -- force the empty case explicitly rather than
    # assume it, then confirm the export never ships an empty
    # <SVCURRENTCOMPANY>.
    client.put("/api/settings", json={"shop_name": ""})
    resp = client.get("/api/reports/tally-export?date_from=2026-07-01&date_to=2026-07-31")
    assert "<SVCURRENTCOMPANY></SVCURRENTCOMPANY>" not in resp.text
    assert "<SVCURRENTCOMPANY>Pushkar Irrigation</SVCURRENTCOMPANY>" in resp.text


def test_tally_export_excludes_out_of_range_dates(client):
    farmer_id = _farmer(client)
    _insert_invoice(farmer_id, "2026-01-01")

    resp = client.get("/api/reports/tally-export?date_from=2026-07-01&date_to=2026-07-31")
    root = ElementTree.fromstring(resp.text)
    vouchers = root.findall(".//VOUCHER")
    assert all(v.find("DATE").text.startswith("202607") for v in vouchers)
