"""End-to-end test of the exact test case from the master prompt / the
reference recording (village Kekat Nimbore -- LGD spelling of the
reference document's "kekatnibhora" -- Gat 152/2, 7/12 area 1.21 ha),
validating the full API path against the numbers confirmed in
REFERENCE_ANALYSIS.md: suggested lateral length, estimated plants/drippers,
and the quotation subtotal/CGST/SGST/subsidy/farmer-payable calculation."""


def test_full_workflow(client):
    districts = client.get("/api/locations/districts").json()
    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    talukas = client.get(f"/api/locations/talukas?district_id={jalgaon['id']}").json()
    jamner = next(t for t in talukas if t["name_en"] == "Jamner")
    villages = client.get(f"/api/locations/villages?taluka_id={jamner['id']}").json()
    village = next(v for v in villages if v["name_en"] == "Kekat Nimbore")

    govt_links = client.get("/api/govt-record-links").json()
    assert any("mahabhumi" in link["url"] for link in govt_links)

    schemes = client.get("/api/schemes").json()
    pocra = next(s for s in schemes if s["code"] == "POCRA")

    farmer = client.post(
        "/api/farmers",
        json={
            "name": "pranav",
            "mobile": "9999999999",
            "category": "General",
            "village_id": village["id"],
            "taluka_id": jamner["id"],
            "district_id": jalgaon["id"],
        },
    ).json()

    parcel = client.post(
        "/api/land-parcels",
        json={
            "farmer_id": farmer["id"],
            "district_id": jalgaon["id"],
            "taluka_id": jamner["id"],
            "village_id": village["id"],
            "survey_gat_no": "152/2",
            "area_712_ha": 1.21,
        },
    ).json()

    # NW is the reference video's own printed corner; NE/SE/SW are derived
    # geodesically to actually form the video's stated 142.009 x 85.206 m
    # rectangle (the video's own raw NE lat/lon does not geodesically match
    # its own printed dimensions — see REFERENCE_ANALYSIS.md addendum).
    corners = [
        {"corner": "NW", "latitude": 20.81021, "longitude": 75.70950, "sequence": 0},
        {"corner": "NE", "latitude": 20.81020434953863, "longitude": 75.71086458339855, "sequence": 1},
        {"corner": "SE", "latitude": 20.809434500497847, "longitude": 75.71086097433886, "sequence": 2},
        {"corner": "SW", "latitude": 20.809440150731284, "longitude": 75.70949639786689, "sequence": 3},
    ]
    resp = client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": corners, "boundary_source": "manual_satellite"})
    parcel = resp.json()
    assert parcel["area_712_ha"] == 1.21  # never overwritten by map-derived area
    assert abs(parcel["area_map_ha"] - 1.21) < 0.01

    geom = client.get(f"/api/land-parcels/{parcel['id']}/geometry").json()
    assert [round(s) for s in geom["side_lengths_m"]] == [142, 85, 142, 85]

    # Regression: dropping back to fewer than 3 corners (e.g. "Clear points"
    # then re-marking just one) must reset area_map_ha, never leave a
    # stale figure from the earlier 4-corner save on screen.
    resp = client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": [corners[0]]})
    parcel_after_clear = resp.json()
    assert parcel_after_clear["area_map_ha"] is None
    assert parcel_after_clear["area_712_ha"] == 1.21  # still untouched

    # Re-marking all 4 restores the correct figure (not the earlier one).
    resp = client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": corners})
    parcel = resp.json()
    assert abs(parcel["area_map_ha"] - 1.21) < 0.01

    sf = client.post(
        "/api/scheme-files",
        json={
            "farmer_id": farmer["id"],
            "land_parcel_id": parcel["id"],
            "scheme_id": pocra["id"],
            "irrigation_area_ha": 1.21,
            "row_spacing_m": 1.2,
            "plant_spacing_m": 0.6,
            "irrigation_set_type": "Drip irrigation (inline)",
        },
    ).json()
    assert sf["file_number"].startswith("POCRA/")

    design = client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={"orientation_mode": "horizontal", "submain_count": 2, "scale_cm_to_m": 10},
    ).json()
    gen = client.post(f"/api/designs/{design['id']}/generate").json()

    # Validated against the reference recording's own printed numbers.
    assert abs(gen["suggested_lateral_length_m"] - 10083.35) < 1
    assert gen["estimated_plants"] == 16806
    assert gen["estimated_drippers"] == 16805

    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_file_id": sf["id"],
            "date": "2026-09-17",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 80,
            "items": [
                {"description": "Main Line 1 — 75mm X 4 KG", "quantity": 59, "unit": "m", "rate_paise": 13000},
                {"description": "Sub Main Line — 63mm X 4 KG", "quantity": 112, "unit": "m", "rate_paise": 9000},
                {"description": "Lateral", "quantity": 10083, "unit": "m", "rate_paise": 1250},
                {"description": "Filter", "quantity": 1, "unit": "No.", "rate_paise": 405300},
                {"description": "Control Ball Valve — 63mm", "quantity": 3, "unit": "No.", "rate_paise": 85100},
            ],
        },
    ).json()

    # Validated against the reference recording's printed quotation totals.
    assert abs(quote["subtotal_paise"] / 100 - 150393.50) < 0.05
    assert abs(quote["grand_total_paise"] / 100 - 157913.18) < 0.05
    assert abs(quote["subsidy_paise"] / 100 - 126330.54) < 0.05
    assert abs(quote["farmer_payable_paise"] / 100 - 31582.64) < 0.05

    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert printed.status_code == 200
    assert "QUOTATION" in printed.text

    inv = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()
    assert inv["invoice_number"]

    supplier = client.post("/api/suppliers", json={"name": "Jain Irrigation Depot"}).json()
    products = client.get("/api/products").json()
    product_id = products[0]["id"]
    # This test runs inside the shared, session-scoped `client` fixture
    # alongside the rest of the suite (see conftest.py) -- other tests
    # earlier in the run can (and do, via GET /api/products/categories's
    # own products[0][0]) legitimately touch this exact same product's
    # stock first. Asserting the balance *increases by* 500 is the
    # correct check; asserting it *equals* 500 assumes this product's
    # stock was untouched before this test ever ran, which was never a
    # guarantee `Product.sort_order` (which repeats per category, not a
    # total order) actually gave.
    balance_before = next(
        (r["balance"] for r in client.get("/api/stock").json() if r["product_id"] == product_id), 0
    )
    client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier["id"],
            "bill_no": "SUP-1",
            "bill_date": "2026-04-10",
            "financial_year": "2026-27",
            "items": [{"product_id": product_id, "quantity": 500, "rate_paise": 10000, "gst_pct": 12}],
        },
    )
    stock = client.get("/api/stock").json()
    row = next(r for r in stock if r["product_id"] == product_id)
    assert row["balance"] == balance_before + 500
