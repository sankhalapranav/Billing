"""Shop branding on printed documents: a logo (once uploaded) and the
GSTIN are embedded in a shared header used by Quotation, Tax Invoice and
Delivery Challan alike -- previously the Tax Invoice template hardcoded
"PUSHKAR IRRIGATION" and an unrelated "Arham" line instead of the
shop's own configured name, and GSTIN was never shown on any printed
document at all despite Settings.gstin already existing.
"""
import io
from datetime import date


def _fresh_product() -> dict:
    from app.db import SessionLocal
    from app.models import Product, ProductCategory

    db = SessionLocal()
    try:
        category = db.query(ProductCategory).filter_by(name="Pipe").first()
        product = Product(
            category_id=category.id, size_spec="Print Branding Test Pipe", unit="m", default_rate_paise=10000
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        return {"id": product.id, "unit": product.unit}
    finally:
        db.close()


def test_logo_upload_rejects_non_image_file(client):
    resp = client.post(
        "/api/settings/logo", files={"file": ("logo.txt", io.BytesIO(b"not an image"), "text/plain")}
    )
    assert resp.status_code == 400


def test_logo_upload_round_trips(client):
    resp = client.post(
        "/api/settings/logo", files={"file": ("logo.png", io.BytesIO(b"\x89PNG fake bytes"), "image/png")}
    )
    assert resp.status_code == 200, resp.text
    settings = resp.json()
    assert settings["logo_path"] == "shop_logo.png"

    fetched = client.get("/api/settings/logo")
    assert fetched.status_code == 200
    assert fetched.content == b"\x89PNG fake bytes"


def test_uploading_a_new_logo_replaces_the_old_one(client):
    client.post("/api/settings/logo", files={"file": ("logo.png", io.BytesIO(b"first"), "image/png")})
    resp = client.post("/api/settings/logo", files={"file": ("logo.jpg", io.BytesIO(b"second"), "image/jpeg")})
    settings = resp.json()
    assert settings["logo_path"] == "shop_logo.jpg"

    fetched = client.get("/api/settings/logo")
    assert fetched.content == b"second"


def test_deleting_the_logo(client):
    client.post("/api/settings/logo", files={"file": ("logo.png", io.BytesIO(b"data"), "image/png")})
    resp = client.delete("/api/settings/logo")
    assert resp.status_code == 200
    assert resp.json()["logo_path"] is None
    assert client.get("/api/settings/logo").status_code == 404


def test_gstin_appears_on_quotation_print(client):
    client.put("/api/settings", json={"gstin": "27AAAAA0000A1Z5", "shop_name": "Test Irrigation Co"})

    farmer = client.post("/api/farmers", json={"name": "Branding Farmer", "mobile": "9777711001"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = _fresh_product()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Branding Item",
                    "quantity": 1,
                    "unit": product["unit"],
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()

    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert printed.status_code == 200
    assert "27AAAAA0000A1Z5" in printed.text
    assert "Test Irrigation Co" in printed.text


def test_gstin_and_shop_name_appear_on_tax_invoice_print_not_hardcoded(client):
    client.put("/api/settings", json={"gstin": "27BBBBB1111B2Z6", "shop_name": "Another Dealer Pvt Ltd"})

    farmer = client.post("/api/farmers", json={"name": "Invoice Branding Farmer", "mobile": "9777711002"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = _fresh_product()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Invoice Branding Item",
                    "quantity": 1,
                    "unit": product["unit"],
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")
    invoices = client.get("/api/invoices").json()
    invoice = next(i for i in invoices if i["farmer_id"] == farmer["id"])

    printed = client.get(f"/api/invoices/{invoice['id']}/print")
    assert printed.status_code == 200
    assert "27BBBBB1111B2Z6" in printed.text
    assert "Another Dealer Pvt Ltd" in printed.text
    # The old hardcoded header text must be gone, not just overshadowed.
    assert "PUSHKAR IRRIGATION" not in printed.text
    assert "अर्हम्" not in printed.text


def test_logo_embedded_as_data_uri_on_printed_documents(client):
    client.post("/api/settings/logo", files={"file": ("logo.png", io.BytesIO(b"fakepngbytes"), "image/png")})

    farmer = client.post("/api/farmers", json={"name": "Logo Print Farmer", "mobile": "9777711003"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = _fresh_product()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Logo Item",
                    "quantity": 1,
                    "unit": product["unit"],
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()

    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "data:image/png;base64," in printed.text


def test_signature_block_shows_this_businesss_own_shop_name(client):
    """_signature_block_html used to default to a literal hardcoded
    "पुष्कर इरिगेशन" (Pushkar Irrigation) regardless of which business's
    document was being printed -- every Quotation/Tax Invoice/Cash Bill
    for every OTHER business's shop name would still show that wrong
    name next to "(Proprietor)". Fixed to always read Settings.shop_name."""
    client.put("/api/settings", json={"gstin": "27CCCCC2222C3Z7", "shop_name": "Yet Another Dealer"})

    farmer = client.post("/api/farmers", json={"name": "Signature Branding Farmer", "mobile": "9777711005"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = _fresh_product()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Signature Branding Item",
                    "quantity": 1,
                    "unit": product["unit"],
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "Yet Another Dealer करीता" in printed.text

    client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")
    invoices = client.get("/api/invoices").json()
    invoice = next(i for i in invoices if i["farmer_id"] == farmer["id"])
    printed_invoice = client.get(f"/api/invoices/{invoice['id']}/print")
    assert "Yet Another Dealer करीता" in printed_invoice.text

    cash_sale = client.post(
        "/api/cash-sales",
        json={"date": date.today().isoformat(), "items": [{"description": "Cash item", "quantity": 1, "rate_paise": 1000}]},
    ).json()
    printed_cash_sale = client.get(f"/api/cash-sales/{cash_sale['id']}/print")
    assert "Yet Another Dealer करीता" in printed_cash_sale.text
    assert "Customer's Signature" in printed_cash_sale.text


def test_no_gstin_means_no_gstin_line_shown(client):
    client.put("/api/settings", json={"gstin": None})
    farmer = client.post("/api/farmers", json={"name": "No GSTIN Farmer", "mobile": "9777711004"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = _fresh_product()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "No GSTIN Item",
                    "quantity": 1,
                    "unit": product["unit"],
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "GSTIN:" not in printed.text
