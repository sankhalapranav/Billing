"""Batch No. is never typed freely on a Tax Invoice line -- it's picked
from real batches already recorded when that product was purchased in
(app/routers/purchases.py::list_batches). This locks in that a purchase's
batch_no round-trips and that the batches endpoint returns only real,
already-recorded lots -- most recent bill first, deduplicated.
"""
from app.db import SessionLocal
from app.models import Product, ProductCategory


def _supplier(client):
    return client.post("/api/suppliers", json={"name": "Batch Test Supplier"}).json()["id"]


def _product(name_suffix: str) -> int:
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe").first()
        product = Product(category_id=category.id, size_spec=f"Batch Test {name_suffix}", unit="m", default_rate_paise=10000)
        db.add(product)
        db.commit()
        db.refresh(product)
        return product.id
    finally:
        db.close()


def _purchase(client, supplier_id, product_id, bill_no, bill_date, batch_no):
    return client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier_id,
            "bill_no": bill_no,
            "bill_date": bill_date,
            "financial_year": "2026-27",
            "items": [{"product_id": product_id, "quantity": 10, "rate_paise": 5000, "gst_pct": 12, "batch_no": batch_no}],
            "component_quantities": {},
        },
    ).json()


def test_batch_no_round_trips_through_a_purchase(client):
    supplier_id = _supplier(client)
    product_id = _product("A")
    purchase = _purchase(client, supplier_id, product_id, "BILL-1", "2026-05-01", "B-2026-014")
    assert purchase["items"][0]["batch_no"] == "B-2026-014"


def test_batches_endpoint_scoped_to_product_most_recent_first(client):
    supplier_id = _supplier(client)
    product_id = _product("B")
    other_product_id = _product("C")

    _purchase(client, supplier_id, product_id, "BILL-2", "2026-04-01", "OLD-BATCH")
    _purchase(client, supplier_id, product_id, "BILL-3", "2026-06-01", "NEW-BATCH")
    _purchase(client, supplier_id, other_product_id, "BILL-4", "2026-07-01", "OTHER-PRODUCT-BATCH")

    batches = client.get(f"/api/purchases/batches?product_id={product_id}").json()
    batch_nos = [b["batch_no"] for b in batches]
    assert batch_nos == ["NEW-BATCH", "OLD-BATCH"]
    assert "OTHER-PRODUCT-BATCH" not in batch_nos


def test_batches_endpoint_without_product_id_returns_everything(client):
    supplier_id = _supplier(client)
    product_id = _product("D")
    _purchase(client, supplier_id, product_id, "BILL-5", "2026-08-01", "ALL-BATCHES-TEST")

    batches = client.get("/api/purchases/batches").json()
    assert "ALL-BATCHES-TEST" in [b["batch_no"] for b in batches]


def test_product_with_no_purchases_has_no_batches(client):
    product_id = _product("E")
    batches = client.get(f"/api/purchases/batches?product_id={product_id}").json()
    assert batches == []


def test_batches_report_remaining_quantity_from_real_boq_allocation(client):
    """remaining_quantity = total purchased - total currently allocated on
    some filing's BOQ -- both real, derived figures, never a stored one."""
    from tests.test_papers import _build_test_file

    supplier_id = _supplier(client)
    product_id = _product("F")
    _purchase(client, supplier_id, product_id, "BILL-6", "2026-05-01", "REMAINING-TEST")

    batches = client.get(f"/api/purchases/batches?product_id={product_id}").json()
    assert batches == [{"batch_no": "REMAINING-TEST", "total_quantity": 10, "allocated_quantity": 0, "remaining_quantity": 10}]

    sf = _build_test_file(client)
    boq = client.get(f"/api/scheme-files/{sf['id']}/boq").json()
    boq[0]["product_id"] = product_id
    boq[0]["batch_no"] = "REMAINING-TEST"
    boq[0]["quantity"] = 4
    client.put(f"/api/scheme-files/{sf['id']}/boq", json=boq)

    batches = client.get(f"/api/purchases/batches?product_id={product_id}").json()
    assert batches == [{"batch_no": "REMAINING-TEST", "total_quantity": 10, "allocated_quantity": 4, "remaining_quantity": 6}]
