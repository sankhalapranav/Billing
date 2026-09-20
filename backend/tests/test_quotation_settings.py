"""Quotation Settings -- what a brand-new quotation opens with (default
crop, spacing, inline/online, CGST/SGST, file expense) and the terms
text printed on every quotation, editable in one place. Matches the
reference recording's own "Quotation Settings" screen. Same singleton
GET/PUT pattern as the existing /api/settings.
"""


def test_quotation_settings_get_initializes_a_row_with_sane_defaults(client):
    settings = client.get("/api/quotation-settings").json()
    assert settings["default_cgst_pct"] == 2.5
    assert settings["default_sgst_pct"] == 2.5
    assert settings["default_file_expense_paise"] == 0
    assert settings["terms_text"] is None
    # No default crop/spacing seeded -- this app ships to other dealers who
    # don't all plant the same crop, same reasoning as Scheme Settings'
    # blank jurisdiction_town (see test_scheme_settings.py).
    assert settings["default_crop_id"] is None
    assert settings["default_spacing_label"] is None


def test_quotation_settings_put_updates_and_persists(client):
    updated = client.put(
        "/api/quotation-settings",
        json={
            "terms_text": "Custom terms line one.\nCustom terms line two.",
            "default_spacing_label": "1.20x0.60",
            "default_irrigation_set_type": "Inline",
            "default_cgst_pct": 6,
            "default_sgst_pct": 6,
            "default_file_expense_paise": 50000,
        },
    ).json()
    assert updated["terms_text"] == "Custom terms line one.\nCustom terms line two."
    assert updated["default_irrigation_set_type"] == "Inline"
    assert updated["default_cgst_pct"] == 6
    assert updated["default_file_expense_paise"] == 50000

    fetched = client.get("/api/quotation-settings").json()
    assert fetched["default_file_expense_paise"] == 50000
    assert fetched["terms_text"] == "Custom terms line one.\nCustom terms line two."


def test_quotation_settings_put_is_a_partial_update(client):
    client.put("/api/quotation-settings", json={"default_cgst_pct": 9})
    again = client.put("/api/quotation-settings", json={"default_sgst_pct": 9}).json()
    assert again["default_cgst_pct"] == 9  # untouched by the second PUT
    assert again["default_sgst_pct"] == 9


def test_custom_terms_text_appears_on_the_printed_quotation(client):
    client.put("/api/quotation-settings", json={"terms_text": "Only pay by cheque or UPI."})
    farmer = client.post("/api/farmers", json={"name": "Terms Test Farmer", "mobile": "9888800095"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-20",
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 0,
            "items": [{"description": "Item", "quantity": 1, "unit": "No.", "rate_paise": 1000}],
        },
    ).json()
    printed = client.get(f"/api/quotations/{quote['id']}/print").text
    assert "Only pay by cheque or UPI." in printed


def test_product_govt_rate_paise_can_be_edited(client):
    categories = client.get("/api/products/categories").json()
    product = categories[0]["products"][0]
    resp = client.put(f"/api/products/{product['id']}?default_rate_paise={product['default_rate_paise']}&govt_rate_paise=12345")
    assert resp.status_code == 200
    assert resp.json()["govt_rate_paise"] == 12345

    listed = client.get(f"/api/products?category={product['category_id']}").json()
    match = next(p for p in listed if p["id"] == product["id"])
    assert match["govt_rate_paise"] == 12345
