"""Delivery Challans are no longer freestanding: each item can point back
at the quotation line it's actually delivering against, so the shop can
see ordered vs. delivered-so-far vs. pending instead of a quotation or
invoice being silently read as "the material was handed over". Creating
a challan also now actually moves stock -- by the quantity really
delivered, never the full quoted quantity -- and is blocked by default
from taking a product negative.
"""
import io
from datetime import date

from app.db import SessionLocal
from app.models import Product, ProductCategory, Settings


def _verify_required_docs(client, farmer_id):
    required = client.get("/api/required-documents").json()
    for req in required:
        upload = client.post(
            f"/api/farmers/{farmer_id}/documents?doc_type={req['doc_type']}",
            files={"file": (f"{req['doc_type']}.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        ).json()
        client.post(f"/api/farmers/{farmer_id}/documents/{upload['id']}/verify", json={})


def _fresh_product(client, name_suffix: str) -> int:
    business_id = int(client.headers["X-Business-Id"])
    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe", business_id=business_id).first()
        product = Product(
            business_id=business_id,
            category_id=category.id,
            size_spec=f"Reconciliation Test {name_suffix}",
            unit="m",
            default_rate_paise=5000,
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        return product.id
    finally:
        db.close()


def _stock_in(client, product_id, quantity, bill_no):
    supplier = client.post("/api/suppliers", json={"name": "Reconciliation Test Supplier"}).json()["id"]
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


def _build_filing_with_quotation_item(client, product_id, ordered_qty, mobile):
    farmer = client.post("/api/farmers", json={"name": "Reconciliation Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    _verify_required_docs(client, farmer["id"])
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_file_id": sf["id"],
            "scheme_id": pocra["id"],
            "date": "2026-12-07",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product_id,
                    "description": "Reconciliation test item",
                    "quantity": ordered_qty,
                    "unit": "m",
                    "rate_paise": 5000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    return sf, quote["items"][0]


def _product_balance(client, product_id):
    rows = client.get("/api/stock").json()
    return next(r["balance"] for r in rows if r["product_id"] == product_id)


def test_reconciliation_tracks_ordered_delivered_and_balance(client):
    product_id = _fresh_product(client, "A")
    _stock_in(client, product_id, 20, "RECON-BILL-1")
    sf, item = _build_filing_with_quotation_item(client, product_id, ordered_qty=10, mobile="9811100001")

    before = client.get(f"/api/delivery-challans/reconciliation?scheme_file_id={sf['id']}").json()
    assert before[0]["ordered"] == 10
    assert before[0]["delivered"] == 0
    assert before[0]["balance"] == 10

    client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [{"product_id": product_id, "quotation_item_id": item["id"], "description": "x", "quantity": 6, "unit": "m"}],
        },
    )

    after = client.get(f"/api/delivery-challans/reconciliation?scheme_file_id={sf['id']}").json()
    assert after[0]["delivered"] == 6
    assert after[0]["balance"] == 4


def test_cannot_deliver_more_than_ordered(client):
    product_id = _fresh_product(client, "B")
    _stock_in(client, product_id, 20, "RECON-BILL-2")
    sf, item = _build_filing_with_quotation_item(client, product_id, ordered_qty=10, mobile="9811100002")

    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [{"product_id": product_id, "quotation_item_id": item["id"], "description": "x", "quantity": 11, "unit": "m"}],
        },
    )
    assert resp.status_code == 400


def test_delivery_challan_decrements_stock_by_delivered_quantity_only(client):
    product_id = _fresh_product(client, "C")
    _stock_in(client, product_id, 20, "RECON-BILL-3")
    sf, item = _build_filing_with_quotation_item(client, product_id, ordered_qty=10, mobile="9811100003")

    client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [{"product_id": product_id, "quotation_item_id": item["id"], "description": "x", "quantity": 6, "unit": "m"}],
        },
    )
    # 20 purchased, only 6 actually delivered -- not the full ordered 10.
    assert _product_balance(client, product_id) == 14


def test_negative_stock_is_blocked_by_default(client):
    product_id = _fresh_product(client, "D")
    _stock_in(client, product_id, 5, "RECON-BILL-4")
    sf, item = _build_filing_with_quotation_item(client, product_id, ordered_qty=10, mobile="9811100004")

    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [{"product_id": product_id, "quotation_item_id": item["id"], "description": "x", "quantity": 8, "unit": "m"}],
        },
    )
    assert resp.status_code == 400
    assert _product_balance(client, product_id) == 5  # untouched -- all-or-nothing, no partial post

    # And no orphan challan was left behind either.
    listed = client.get(f"/api/delivery-challans?scheme_file_id={sf['id']}").json()
    assert listed == []


def test_negative_stock_allowed_with_shop_wide_setting(client):
    product_id = _fresh_product(client, "E")
    _stock_in(client, product_id, 5, "RECON-BILL-5")
    sf, item = _build_filing_with_quotation_item(client, product_id, ordered_qty=10, mobile="9811100005")

    client.put("/api/settings", json={"allow_negative_stock": True})
    try:
        resp = client.post(
            "/api/delivery-challans",
            json={
                "scheme_file_id": sf["id"],
                "date": date.today().isoformat(),
                "items": [{"product_id": product_id, "quotation_item_id": item["id"], "description": "x", "quantity": 8, "unit": "m"}],
            },
        )
        assert resp.status_code == 200, resp.text
        assert _product_balance(client, product_id) == -3
    finally:
        client.put("/api/settings", json={"allow_negative_stock": False})


def test_negative_stock_allowed_with_per_challan_override(client):
    product_id = _fresh_product(client, "F")
    _stock_in(client, product_id, 5, "RECON-BILL-6")
    sf, item = _build_filing_with_quotation_item(client, product_id, ordered_qty=10, mobile="9811100006")

    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "allow_negative_stock": True,
            "items": [{"product_id": product_id, "quotation_item_id": item["id"], "description": "x", "quantity": 8, "unit": "m"}],
        },
    )
    assert resp.status_code == 200, resp.text
    assert _product_balance(client, product_id) == -3
