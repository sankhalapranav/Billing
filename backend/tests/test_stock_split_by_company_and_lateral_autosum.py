"""Three things the shop asked for after buying lateral pipe from two real
suppliers on the same day (Basant Agro Tech and Paragon Irrigation):

1. The same catalog size bought from two different authorised companies
   must never be pooled into one balance -- Current Stock keeps a
   separate running balance per (product, manufacturing_company), the
   same way the regulatory Stock Book already does per company.
2. The Lateral BIS-category quantity (for Annexure 5(A)/Stock Book) is
   never hand-typed when the bill's own product lines are themselves
   Lateral-category products -- it's summed straight from the real
   12mm/16mm variants actually bought (see routers/purchases.py).
3. Empty stock doesn't show: a catalog size never actually bought gets no
   row at all (not a permanent "0" filler line), and a size that WAS
   bought but is now fully used up drops off Current Stock too -- it
   still appears in Low Stock, where a zero balance is the warning.
"""
from app.db import SessionLocal
from app.models import Product, ProductCategory


def _lateral_product_id(size_prefix: str) -> int:
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Lateral").first()
        product = db.query(Product).filter(
            Product.category_id == category.id, Product.size_spec.like(f"{size_prefix}%")
        ).first()
        return product.id
    finally:
        db.close()


def _purchase(client, supplier_id, company_id, bill_no, items, component_quantities=None):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "manufacturing_company_id": company_id,
            "bill_no": bill_no,
            "bill_date": "2026-11-19",
            "financial_year": "2026-27",
            "items": items,
            "component_quantities": component_quantities or {},
        },
    )


def test_same_product_bought_from_two_companies_keeps_separate_balances(client):
    supplier = client.post("/api/suppliers", json={"name": "Split Stock Supplier"}).json()["id"]
    basant = client.post("/api/manufacturing-companies", json={"name": "Basant Agro Tech (I) Ltd"}).json()["id"]
    paragon = client.post("/api/manufacturing-companies", json={"name": "Paragon Irrigation Pvt Ltd"}).json()["id"]
    product_id = _lateral_product_id("16mm")

    r1 = _purchase(
        client, supplier, basant, "SB/26-27/794",
        items=[{"product_id": product_id, "quantity": 500, "rate_paise": 1000, "gst_pct": 5}],
    )
    assert r1.status_code == 200, r1.text
    r2 = _purchase(
        client, supplier, paragon, "MH/26-27/1229",
        items=[{"product_id": product_id, "quantity": 350, "rate_paise": 950, "gst_pct": 5}],
    )
    assert r2.status_code == 200, r2.text

    rows = [r for r in client.get("/api/stock").json() if r["product_id"] == product_id]
    by_company = {r["manufacturing_company_id"]: r["balance"] for r in rows}
    assert by_company[basant] == 500
    assert by_company[paragon] == 350
    assert len(rows) == 2  # never pooled into one combined row

    names = {r["manufacturing_company_id"]: r["manufacturing_company_name"] for r in rows}
    assert names[basant] == "Basant Agro Tech (I) Ltd"
    assert names[paragon] == "Paragon Irrigation Pvt Ltd"


def test_untouched_product_is_not_listed_at_all(client):
    product_id = _lateral_product_id("12mm X 4 X 50cm X 2 Class")
    assert not [r for r in client.get("/api/stock").json() if r["product_id"] == product_id]
    assert not [r for r in client.get("/api/stock/low").json() if r["product_id"] == product_id]


def test_sold_out_to_zero_drops_off_current_stock_but_stays_on_low_stock(client):
    supplier = client.post("/api/suppliers", json={"name": "Sold Out Supplier"}).json()["id"]
    company = client.post("/api/manufacturing-companies", json={"name": "Sold Out Company"}).json()["id"]
    product_id = _lateral_product_id("12mm X 4 X 60cm X 2 Class")

    r1 = _purchase(
        client, supplier, company, "SOLDOUT-IN",
        items=[{"product_id": product_id, "quantity": 100, "rate_paise": 1000, "gst_pct": 5}],
    )
    assert r1.status_code == 200, r1.text
    assert any(
        r["product_id"] == product_id and r["manufacturing_company_id"] == company
        for r in client.get("/api/stock").json()
    )

    farmer = client.post("/api/farmers", json={"name": "Sold Out Farmer", "mobile": "9811100099"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-11-19",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "manufacturing_company_id": company,
            "items": [
                {
                    "product_id": product_id,
                    "description": "Sold out test item",
                    "quantity": 100,
                    "unit": "m",
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    invoice_id = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()["invoice_id"]
    assert invoice_id

    current = [r for r in client.get("/api/stock").json() if r["product_id"] == product_id]
    assert not current  # balance is now 0 -- drops off Current Stock
    low = [
        r
        for r in client.get("/api/stock/low").json()
        if r["product_id"] == product_id and r["manufacturing_company_id"] == company
    ]
    assert low and low[0]["balance"] == 0  # but still flagged as low/out of stock


def test_lateral_component_quantity_is_summed_from_the_products_actually_bought(client):
    supplier = client.post("/api/suppliers", json={"name": "Lateral Autosum Supplier"}).json()["id"]
    company = client.post("/api/manufacturing-companies", json={"name": "Lateral Autosum Company"}).json()["id"]
    sixteen_mm = _lateral_product_id("16mm X 4 X 40cm")
    twelve_mm = _lateral_product_id("12mm X 4 X 40cm X 3 Class")

    resp = _purchase(
        client, supplier, company, "AUTOSUM-1",
        items=[
            {"product_id": sixteen_mm, "quantity": 35000, "rate_paise": 957, "gst_pct": 5},
            {"product_id": twelve_mm, "quantity": 12500, "rate_paise": 819, "gst_pct": 5},
        ],
        # Deliberately sent too, to prove the derived sum overrides a
        # stale/incorrect hand-typed number rather than being added to it.
        component_quantities={"lateral": 1},
    )
    assert resp.status_code == 200, resp.text

    book = client.get(f"/api/stock/book?company_id={company}&financial_year=2026-27").json()
    assert book["closing_balances"]["lateral"] == 47500  # 35000 + 12500, never the hand-typed 1


def test_lateral_quantity_stays_hand_typed_when_no_lateral_products_on_the_bill(client):
    supplier = client.post("/api/suppliers", json={"name": "No Lateral Products Supplier"}).json()["id"]
    company = client.post("/api/manufacturing-companies", json={"name": "No Lateral Products Company"}).json()["id"]

    resp = _purchase(
        client, supplier, company, "NOLATERAL-1",
        items=[],
        component_quantities={"lateral": 42},
    )
    assert resp.status_code == 200, resp.text

    book = client.get(f"/api/stock/book?company_id={company}&financial_year=2026-27").json()
    assert book["closing_balances"]["lateral"] == 42
