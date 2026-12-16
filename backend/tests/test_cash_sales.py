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


def test_defaults_to_cash_prefix_and_gst_inclusive(client):
    """A bill created without specifying gst_inclusive is inclusive by
    default -- the frontend no longer offers an exclusive-rate entry at
    all. With no per-item gst_pct given (and no product to infer one
    from), the item carries 0% GST, so the whole bill is taxable value
    with nothing to back out."""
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
    assert bill["gst_inclusive"] is True
    assert bill["subtotal_paise"] == 3000
    assert bill["taxable_value_paise"] == 3000
    assert bill["cgst_paise"] == 0
    assert bill["sgst_paise"] == 0
    # Inclusive: nothing is added on top of the (already-inclusive) subtotal.
    assert bill["total_paise"] == 3000


def test_gst_inclusive_formula_with_per_item_rates_intra_state(client):
    """taxable = inclusive_amount / (1 + rate/100); gst = amount -
    taxable; CGST = SGST = gst/2 for an intra-state bill -- the exact
    formula from the brief, exercised with two different per-item GST
    rates on one bill."""
    product_id = _fresh_product(client, "A")
    _stock_in(client, product_id, 20, "CASHTEST-BILL-1")
    before = _product_balance(client, product_id)

    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "customer_name": "Walk-in Ramesh",
            "customer_mobile": "9900011122",
            "items": [
                {
                    "product_id": product_id,
                    "description": "Catalog item",
                    "quantity": 4,
                    "unit": "No.",
                    "rate_paise": 5000,
                    "gst_pct": 18,
                    "sort_order": 0,
                },
                {
                    "product_id": None,
                    "description": "One-off fitting charge",
                    "quantity": 1,
                    "unit": "No.",
                    "rate_paise": 1500,
                    "gst_pct": 12,
                    "sort_order": 1,
                },
            ],
        },
    ).json()

    assert bill["subtotal_paise"] == 4 * 5000 + 1500
    item0, item1 = bill["items"][0], bill["items"][1]
    expected_taxable_0 = round(20000 / 1.18)
    expected_taxable_1 = round(1500 / 1.12)
    assert item0["taxable_value_paise"] == expected_taxable_0
    assert item0["gst_paise"] == 20000 - expected_taxable_0
    assert item1["taxable_value_paise"] == expected_taxable_1
    assert item1["gst_paise"] == 1500 - expected_taxable_1

    expected_taxable_total = expected_taxable_0 + expected_taxable_1
    expected_gst_total = bill["subtotal_paise"] - expected_taxable_total
    assert bill["taxable_value_paise"] == expected_taxable_total
    assert bill["cgst_paise"] + bill["sgst_paise"] == expected_gst_total
    assert abs(bill["cgst_paise"] - bill["sgst_paise"]) <= 1  # split evenly, never off by more than rounding
    assert bill["igst_paise"] == 0
    # Inclusive: total is just the subtotal, GST never added on top.
    assert bill["total_paise"] == bill["subtotal_paise"]
    assert len(bill["items"]) == 2

    # Only the catalog line (product_id set) moves stock -- the free-text
    # line is never checked against or deducted from inventory.
    after = _product_balance(client, product_id)
    assert after == before - 4


def test_gst_inclusive_interstate_uses_igst_not_cgst_sgst(client):
    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "is_interstate": True,
            "items": [
                {"description": "Interstate item", "quantity": 1, "rate_paise": 11800, "gst_pct": 18, "sort_order": 0}
            ],
        },
    ).json()
    assert bill["is_interstate"] is True
    expected_taxable = round(11800 / 1.18)
    assert bill["taxable_value_paise"] == expected_taxable
    assert bill["igst_paise"] == 11800 - expected_taxable
    assert bill["cgst_paise"] == 0
    assert bill["sgst_paise"] == 0
    assert bill["total_paise"] == 11800


def test_item_gst_pct_defaults_from_product_when_not_given(client):
    business_id = int(client.headers["X-Business-Id"])
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe", business_id=business_id).first()
        product = Product(
            business_id=business_id,
            category_id=category.id,
            size_spec="GST Default Test Product",
            unit="No.",
            default_rate_paise=1000,
            gst_pct=12,
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        product_id = product.id
    finally:
        db.close()

    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "items": [
                {"product_id": product_id, "description": "No explicit rate", "quantity": 1, "rate_paise": 1120, "sort_order": 0}
            ],
        },
    ).json()
    assert bill["items"][0]["gst_pct"] == 12
    assert bill["items"][0]["taxable_value_paise"] == round(1120 / 1.12)


def test_legacy_exclusive_of_gst_path_still_works_when_explicitly_requested(client):
    """gst_inclusive=False preserves the pre-existing behaviour exactly
    -- a flat bill-level cgst_pct/sgst_pct added on top of the item
    rate, never a per-item computation. Nothing currently in the
    frontend sends this, but the backend path must keep working: a
    historical bill's own row was always written this way and is never
    recomputed, and this proves the code that wrote it hasn't bit-rotted."""
    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "gst_inclusive": False,
            "cgst_pct": 9,
            "sgst_pct": 9,
            "items": [{"description": "Old-style item", "quantity": 2, "rate_paise": 5000, "sort_order": 0}],
        },
    ).json()
    assert bill["gst_inclusive"] is False
    assert bill["subtotal_paise"] == 10000
    assert bill["cgst_paise"] == round(10000 * 0.09)
    assert bill["sgst_paise"] == round(10000 * 0.09)
    assert bill["total_paise"] == 10000 + bill["cgst_paise"] + bill["sgst_paise"]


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


def test_print_view_shows_inclusive_gst_breakdown_and_village(client):
    districts = client.get("/api/locations/districts").json()
    taluka_list = client.get(f"/api/locations/talukas?district_id={districts[0]['id']}").json()
    village = client.get(f"/api/locations/villages?taluka_id={taluka_list[0]['id']}").json()[0]

    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "customer_name": "Print Inclusive Customer",
            "village_id": village["id"],
            "items": [{"description": "Printable inclusive item", "quantity": 2, "rate_paise": 1180, "gst_pct": 18}],
        },
    ).json()
    resp = client.get(f"/api/cash-sales/{bill['id']}/print")
    assert resp.status_code == 200
    assert village["name_en"] in resp.text
    assert "Taxable Value" in resp.text
    assert "Rate (Incl. GST)" in resp.text
    assert "GST%" in resp.text
    assert "Amount in words" in resp.text
    assert "Customer's Signature" in resp.text


def test_print_view_legacy_exclusive_bill_shows_old_layout_not_new_columns(client):
    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "gst_inclusive": False,
            "cgst_pct": 9,
            "sgst_pct": 9,
            "items": [{"description": "Printable legacy item", "quantity": 2, "rate_paise": 5000}],
        },
    ).json()
    resp = client.get(f"/api/cash-sales/{bill['id']}/print")
    assert resp.status_code == 200
    assert "Subtotal" in resp.text
    assert "Taxable Value" not in resp.text
    assert "GST%" not in resp.text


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


def test_village_is_resolved_to_a_name_from_the_shared_master(client):
    # Reuses an already-seeded village from the real Maharashtra master
    # (app/seed.py) rather than creating a new district/taluka/village --
    # those are a shared, non-tenant table, and test_locations.py's own
    # "all 36 districts are seeded, nothing extra" test would otherwise
    # see this test's leftover row if it happened to run afterwards.
    districts = client.get("/api/locations/districts").json()
    district = districts[0]
    talukas = client.get(f"/api/locations/talukas?district_id={district['id']}").json()
    taluka = talukas[0]
    villages = client.get(f"/api/locations/villages?taluka_id={taluka['id']}").json()
    village = villages[0]

    bill = client.post(
        "/api/cash-sales",
        json={
            "date": "2026-12-08",
            "village_id": village["id"],
            "items": [{"description": "Item", "quantity": 1, "rate_paise": 1000}],
        },
    ).json()
    assert bill["village_id"] == village["id"]
    assert bill["village"] == village["name_en"]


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
