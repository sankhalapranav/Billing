"""Cash Bill -- a walk-in, pay-now-take-now bill for miscellaneous
products, entirely separate from the farmer/scheme/Quotation pipeline:
no farmer record, no scheme file, paid in full at the counter. A line
can be picked from Products (moves stock) or typed free-text (never
touches stock)."""
from app.db import SessionLocal
from app.models import Product, ProductCategory


def _fresh_product(client, name_suffix: str) -> int:
    business_id = int(client.headers["X-Business-Id"])
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe", business_id=business_id).first()
        product = Product(
            business_id=business_id,
            category_id=category.id,
            size_spec=f"Cash Sale Test {name_suffix}",
            unit="No.",
            default_rate_paise=5000,
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        return product.id
    finally:
        db.close()


def _stock_in(client, product_id, quantity, bill_no):
    supplier = client.post("/api/suppliers", json={"name": "Cash Sale Test Supplier"}).json()["id"]
    client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier,
            "bill_no": bill_no,
            "bill_date": "2026-11-01",
            "financial_year": "2026-27",
            "items": [{"product_id": product_id, "quantity": quantity, "rate_paise": 5000, "gst_pct": 18}],
            "component_quantities": {},
        },
    )


def _product_balance(client, product_id):
    rows = client.get("/api/stock").json()
    match = next((r for r in rows if r["product_id"] == product_id), None)
    return match["balance"] if match else 0.0


def test_defaults_to_cash_prefix_and_shop_gst_defaults(client):
    settings = client.get("/api/settings").json()
    assert settings["cash_sale_prefix"] == "CASH"

    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "items": [
                {"description": "Misc hose clamp", "quantity": 3, "unit": "No.", "rate_paise": 1000, "sort_order": 0}
            ],
        },
    ).json()
    assert bill["bill_number"].startswith("CASH/")
    assert bill["cgst_pct"] == settings["default_cgst_pct"]
    assert bill["sgst_pct"] == settings["default_sgst_pct"]
    assert bill["subtotal_paise"] == 3000
    assert bill["total_paise"] == 3000 + bill["cgst_paise"] + bill["sgst_paise"]


def test_mixed_product_and_free_text_lines(client):
    product_id = _fresh_product(client, "A")
    _stock_in(client, product_id, 20, "CASHTEST-BILL-1")
    before = _product_balance(client, product_id)

    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "customer_name": "Walk-in Ramesh",
            "customer_mobile": "9900011122",
            "cgst_pct": 9,
            "sgst_pct": 9,
            "items": [
                {
                    "product_id": product_id,
                    "description": "Catalog item",
                    "quantity": 4,
                    "unit": "No.",
                    "rate_paise": 5000,
                    "sort_order": 0,
                },
                {
                    "product_id": None,
                    "description": "One-off fitting charge",
                    "quantity": 1,
                    "unit": "No.",
                    "rate_paise": 1500,
                    "sort_order": 1,
                },
            ],
        },
    ).json()

    assert bill["subtotal_paise"] == 4 * 5000 + 1500
    assert bill["cgst_paise"] == round(bill["subtotal_paise"] * 0.09)
    assert bill["sgst_paise"] == round(bill["subtotal_paise"] * 0.09)
    assert len(bill["items"]) == 2

    # Only the catalog line (product_id set) moves stock -- the free-text
    # line is never checked against or deducted from inventory.
    after = _product_balance(client, product_id)
    assert after == before - 4


def test_own_number_series_independent_of_other_documents(client):
    client.put("/api/settings", json={"cash_sale_prefix": "MISC"})
    try:
        bill = client.post(
            "/api/cash-sales",
            json={"date": "2026-12-08", "items": [{"description": "Item", "quantity": 1, "rate_paise": 500}]},
        ).json()
        assert bill["bill_number"].startswith("MISC/")
    finally:
        client.put("/api/settings", json={"cash_sale_prefix": "CASH"})


def test_rejects_a_bill_with_no_items(client):
    resp = client.post("/api/cash-sales", json={"date": "2026-12-08", "items": []})
    assert resp.status_code == 400


def test_print_view_renders(client):
    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "customer_name": "Print Test Customer",
            "items": [{"description": "Printable item", "quantity": 2, "rate_paise": 2500}],
        },
    ).json()
    resp = client.get(f"/api/cash-sales/{bill['id']}/print")
    assert resp.status_code == 200
    assert bill["bill_number"] in resp.text
    assert "Print Test Customer" in resp.text


def test_list_and_get(client):
    created = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "customer_name": "Listed Customer",
            "items": [{"description": "Item", "quantity": 1, "rate_paise": 1000}],
        },
    ).json()
    listing = client.get("/api/cash-sales").json()
    assert any(b["id"] == created["id"] for b in listing)

    searched = client.get("/api/cash-sales?search=Listed Customer").json()
    assert any(b["id"] == created["id"] for b in searched)

    fetched = client.get(f"/api/cash-sales/{created['id']}").json()
    assert fetched["bill_number"] == created["bill_number"]
