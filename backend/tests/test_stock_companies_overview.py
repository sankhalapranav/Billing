"""GET /api/stock/companies-overview -- the reference app's own माझा
स्टॉक screen, which groups the existing per-company Stock Book
(app/services/ledger.py::stock_book) by company instead of making the
operator pick one from a bare dropdown before seeing anything. Same
Purchase/Invoice fixture shapes test_ledger.py's own tests already use.
"""
import itertools

from app.db import SessionLocal
from app.models import Invoice, InvoiceItem, Product, ProductCategory, SchemeFile

FY = "2097-98"

_seq = itertools.count(1)


def _company(client) -> int:
    n = next(_seq)
    return client.post(
        "/api/manufacturing-companies", json={"name": f"Overview Test Co {n}", "gstin": f"27OVW{n}"}
    ).json()["id"]


def _supplier(client) -> int:
    return client.post("/api/suppliers", json={"name": "Overview Test Supplier"}).json()["id"]


def _product_mapped_to_pipe() -> int:
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe").first()
        n = next(_seq)
        product = Product(category_id=category.id, size_spec=f"Overview Test Item {n}", unit="No.", default_rate_paise=1000)
        db.add(product)
        db.commit()
        return product.id
    finally:
        db.close()


def _purchase(client, supplier_id, company_id, bill_no, pipe_qty):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "manufacturing_company_id": company_id,
            "bill_no": bill_no,
            "bill_date": f"{FY[:4]}-05-01",
            "financial_year": FY,
            "items": [],
            "component_quantities": {"pvc_pipe": pipe_qty},
        },
    ).json()


def _scheme_file_for_company(client, farmer_id, company_id) -> int:
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post("/api/scheme-files", json={"farmer_id": farmer_id, "scheme_id": pocra["id"]}).json()
    db = SessionLocal()
    try:
        row = db.get(SchemeFile, sf["id"])
        row.manufacturing_company_id = company_id
        db.commit()
    finally:
        db.close()
    return sf["id"]


def _insert_invoice(farmer_id, scheme_file_id, invoice_number, product_id, qty):
    db = SessionLocal()
    try:
        total = round(qty * 1000)
        invoice = Invoice(
            business_id=db.get(SchemeFile, scheme_file_id).business_id,
            farmer_id=farmer_id,
            scheme_file_id=scheme_file_id,
            invoice_number=invoice_number,
            date=f"{FY[:4]}-06-01",
            subtotal_paise=total,
            total_paise=total,
            paid_paise=0,
            balance_paise=total,
            status="unpaid",
        )
        db.add(invoice)
        db.flush()
        db.add(
            InvoiceItem(
                invoice_id=invoice.id, product_id=product_id, description="test item",
                quantity=qty, unit="No.", rate_paise=1000, amount_paise=total,
            )
        )
        db.commit()
    finally:
        db.close()


def test_company_with_no_activity_is_excluded(client):
    company_id = _company(client)
    rows = client.get(f"/api/stock/companies-overview?financial_year={FY}").json()
    assert all(r["company_id"] != company_id for r in rows)


def test_company_with_positive_balance_shows_zero_negatives(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier_id, company_id, "OV-1", pipe_qty=20)

    rows = client.get(f"/api/stock/companies-overview?financial_year={FY}").json()
    row = next(r for r in rows if r["company_id"] == company_id)
    assert row["item_count"] >= 1
    assert row["negative_count"] == 0


def test_overselling_a_company_s_stock_shows_up_as_negative(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    farmer_id = client.post("/api/farmers", json={"name": "Overview Test Farmer", "mobile": "9001112223"}).json()["id"]
    product_id = _product_mapped_to_pipe()
    scheme_file_id = _scheme_file_for_company(client, farmer_id, company_id)

    _purchase(client, supplier_id, company_id, "OV-2", pipe_qty=5)
    _insert_invoice(farmer_id, scheme_file_id, "OV-INV-1", product_id, qty=12)

    rows = client.get(f"/api/stock/companies-overview?financial_year={FY}").json()
    row = next(r for r in rows if r["company_id"] == company_id)
    assert row["negative_count"] >= 1
