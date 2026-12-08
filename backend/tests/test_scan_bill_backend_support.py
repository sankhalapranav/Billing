"""Backend support for the frontend's Scan Bill feature: filtering
purchases by supplier (so the Add Bill form can warn on a duplicate bill
number for the same supplier) and a per-supplier scan template (the
Qty/Rate/Amount column x-positions a parse last found for that
supplier's invoices, reused as a fallback when a later bill's header
isn't cleanly machine-findable)."""
from app.db import SessionLocal
from app.models import Product, ProductCategory


def _fresh_product() -> int:
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe").first()
        product = Product(category_id=category.id, size_spec="Scan Bill Test Product", unit="No.", default_rate_paise=1000)
        db.add(product)
        db.commit()
        db.refresh(product)
        return product.id
    finally:
        db.close()


def _make_purchase(client, supplier_id, bill_no, product_id):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "bill_no": bill_no,
            "bill_date": "2026-12-08",
            "financial_year": "2026-27",
            "items": [{"product_id": product_id, "quantity": 1, "rate_paise": 1000, "gst_pct": 0}],
            "component_quantities": {},
        },
    )


def test_list_purchases_can_filter_by_supplier(client):
    product_id = _fresh_product()
    supplier_a = client.post("/api/suppliers", json={"name": "Scan Test Supplier A"}).json()["id"]
    supplier_b = client.post("/api/suppliers", json={"name": "Scan Test Supplier B"}).json()["id"]
    _make_purchase(client, supplier_a, "A-BILL-1", product_id)
    _make_purchase(client, supplier_b, "B-BILL-1", product_id)

    only_a = client.get(f"/api/purchases?supplier_id={supplier_a}").json()
    assert all(p["supplier_id"] == supplier_a for p in only_a)
    assert any(p["bill_no"] == "A-BILL-1" for p in only_a)
    assert not any(p["bill_no"] == "B-BILL-1" for p in only_a)


def test_supplier_scan_template_round_trip(client):
    supplier_id = client.post("/api/suppliers", json={"name": "Scan Template Supplier"}).json()["id"]

    missing = client.get(f"/api/suppliers/{supplier_id}/scan-template")
    assert missing.status_code == 404

    saved = client.put(
        f"/api/suppliers/{supplier_id}/scan-template",
        json={"qty_x_frac": 0.62, "rate_x_frac": 0.78, "amount_x_frac": 0.91},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["qty_x_frac"] == 0.62

    fetched = client.get(f"/api/suppliers/{supplier_id}/scan-template").json()
    assert fetched["rate_x_frac"] == 0.78

    # A later successful parse overwrites, never duplicates, this supplier's row.
    updated = client.put(
        f"/api/suppliers/{supplier_id}/scan-template",
        json={"qty_x_frac": 0.60, "rate_x_frac": 0.77, "amount_x_frac": None},
    )
    assert updated.json()["amount_x_frac"] is None
    assert updated.json()["id"] == saved.json()["id"]


def test_scan_template_requires_a_real_supplier(client):
    resp = client.put("/api/suppliers/999999/scan-template", json={"qty_x_frac": 0.5})
    assert resp.status_code == 404
