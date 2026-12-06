"""Quick Quotation: generate a quotation straight from Area (ha) for a
brand-new farmer, with no scheme file / map / design required first.
`GET /quotations/materials-by-area` is the material-list half (same
dealer reference table `boq.py::from_area_lookup` uses, reused via
`services/catalog_lookup.py` so both routers auto-link to the same real
catalog products/rates); the frontend then creates the farmer and posts
the quotation itself through the ordinary `POST /farmers` /
`POST /quotations` endpoints -- no new farmer/quotation-creation
endpoint was needed for that half.
"""


def test_materials_by_area_links_real_products_same_as_boq(client):
    items = client.get("/api/quotations/materials-by-area?area_ha=1.21&lateral_spacing=1.20x0.60").json()

    pipe_63 = next(i for i in items if "63mm X 4 KG" in i["description"])
    assert pipe_63["product_id"] is not None
    assert pipe_63["rate_paise"] == 9000  # seeded "63mm X 4 KG" Pipe product: rate_rupees=90

    valve = next(i for i in items if "Control Ball Valve" in i["description"] and "63mm" in i["description"])
    assert valve["product_id"] is not None
    assert valve["rate_paise"] == 85100  # seeded "63mm" Control Ball Valve product: rate_rupees=851

    lateral = next(i for i in items if i["description"].startswith("Lateral"))
    assert lateral["product_id"] is None
    assert lateral["rate_paise"] == 0


def test_materials_by_area_links_lateral_once_a_size_is_given(client):
    items = client.get(
        "/api/quotations/materials-by-area?area_ha=1.21&lateral_spacing=1.20x0.60&lateral_size=12mm"
    ).json()
    lateral = next(i for i in items if i["description"].startswith("Lateral"))
    assert lateral["product_id"] is not None


def test_materials_by_area_rejects_unknown_spacing(client):
    resp = client.get("/api/quotations/materials-by-area?area_ha=1.21&lateral_spacing=nonsense")
    assert resp.status_code == 400


def test_materials_by_area_route_is_not_swallowed_by_quotation_id_route(client):
    """GET /quotations/materials-by-area must never be caught by
    GET /quotations/{quotation_id} (which would try to parse
    "materials-by-area" as an int and 422) -- route registration order
    in quotations.py matters here."""
    resp = client.get("/api/quotations/materials-by-area?area_ha=1.0&lateral_spacing=1.20x0.60")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_quick_quotation_end_to_end_new_farmer_no_scheme_file(client):
    """The actual flow the frontend drives: type a brand-new farmer's
    name/village/mobile (never picked from the existing farmer list),
    fetch the area-based material list, then save the quotation -- all
    without ever creating a scheme file or land parcel."""
    farmer = client.post(
        "/api/farmers", json={"name": "Walk-in Farmer", "mobile": "9888800001", "address": "Kekatnibhora"}
    ).json()
    assert farmer["address"] == "Kekatnibhora"

    items = client.get("/api/quotations/materials-by-area?area_ha=1.21&lateral_spacing=1.20x0.60").json()

    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-19",
            "area_ha": 1.21,
            "spacing_label": "1.20x0.60",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": items,
        },
    ).json()

    assert quote["farmer_id"] == farmer["id"]
    assert quote["scheme_file_id"] is None
    assert quote["area_ha"] == 1.21
    assert quote["subtotal_paise"] > 0
    assert quote["grand_total_paise"] > quote["subtotal_paise"]  # GST added on top

    # A fresh GET carries the same area (it's a stored fact, not just
    # something returned by the create call).
    fetched = client.get(f"/api/quotations/{quote['id']}").json()
    assert fetched["area_ha"] == 1.21

    # The print view shows a real area (from the quotation itself, since
    # there's no land parcel to read it from) and the walk-in farmer's
    # village, not a blank dash.
    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "1.21 ha" in printed.text
    assert "Kekatnibhora" in printed.text
    assert "Walk-in Farmer" in printed.text
