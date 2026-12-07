"""Quotation-first workflow: a quotation is drafted standalone (no
SchemeFile/LandParcel needed yet) at intake, and POST
/quotations/{id}/convert-to-filing turns it into a real filing only once
the farmer confirms -- carrying farmer/land/scheme/area/lateral size/
items forward with no duplicate entry, and never creating a second
filing if called again on an already-converted quotation.
"""


def _locations(client):
    districts = client.get("/api/locations/districts").json()
    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    talukas = client.get(f"/api/locations/talukas?district_id={jalgaon['id']}").json()
    jamner = next(t for t in talukas if t["name_en"] == "Jamner")
    villages = client.get(f"/api/locations/villages?taluka_id={jamner['id']}").json()
    village = next(v for v in villages if v["name_en"] == "Kekat Nimbore")
    return jalgaon["id"], jamner["id"], village["id"]


def _build_intake_quotation(client, farmer_name="Convert Test Farmer", mobile="9222233334"):
    farmer = client.post("/api/farmers", json={"name": farmer_name, "mobile": mobile}).json()
    district_id, taluka_id, village_id = _locations(client)
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = client.get("/api/products/categories").json()[0]["products"][0]

    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": "2026-12-07",
            "area_ha": 1.21,
            "land_district_id": district_id,
            "land_taluka_id": taluka_id,
            "land_village_id": village_id,
            "survey_gat_no": "152/2",
            "land_area_ha": 2.0,
            "lateral_size": "16mm",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Test item",
                    "quantity": 10,
                    "unit": product["unit"],
                    "rate_paise": 5000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    return farmer, quote


def test_convert_creates_a_filing_carrying_everything_forward(client):
    farmer, quote = _build_intake_quotation(client)

    resp = client.post(f"/api/quotations/{quote['id']}/convert-to-filing")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["already_converted"] is False
    scheme_file_id = body["scheme_file_id"]

    sf = client.get(f"/api/scheme-files/{scheme_file_id}").json()
    assert sf["farmer_id"] == farmer["id"]
    assert sf["irrigation_area_ha"] == 1.21
    assert sf["lateral_size"] == "16mm"
    assert sf["land_parcel_id"] is not None

    parcel = client.get(f"/api/land-parcels/{sf['land_parcel_id']}").json()
    assert parcel["survey_gat_no"] == "152/2"
    assert parcel["area_712_ha"] == 2.0

    boq = client.get(f"/api/scheme-files/{scheme_file_id}/boq").json()
    assert len(boq) == 1
    assert boq[0]["quantity"] == 10
    assert boq[0]["rate_paise"] == 5000

    # The quotation itself now points at the filing it created.
    updated_quote = client.get(f"/api/quotations/{quote['id']}").json()
    assert updated_quote["scheme_file_id"] == scheme_file_id


def test_convert_is_idempotent(client):
    _, quote = _build_intake_quotation(client, "Convert Idempotent Farmer", "9222233335")
    first = client.post(f"/api/quotations/{quote['id']}/convert-to-filing").json()
    second = client.post(f"/api/quotations/{quote['id']}/convert-to-filing").json()
    assert second["scheme_file_id"] == first["scheme_file_id"]
    assert second["already_converted"] is True

    sf = client.get(f"/api/scheme-files?farmer_id={quote['farmer_id']}").json() if False else None
    # Only one filing exists for this farmer from this conversion.
    all_files = client.get("/api/scheme-files", params={"search": "9222233335"}).json()
    assert len(all_files) == 1


def test_convert_without_a_scheme_is_rejected(client):
    farmer = client.post("/api/farmers", json={"name": "No Scheme Farmer", "mobile": "9222233336"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-12-07",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [],
        },
    ).json()
    resp = client.post(f"/api/quotations/{quote['id']}/convert-to-filing")
    assert resp.status_code == 400


def test_convert_reuses_an_existing_matching_land_parcel(client):
    """A second quotation for the same farmer/village/survey number
    reuses the land parcel the first conversion created, instead of
    making a duplicate -- the "multiple lands, but no duplicate entry"
    rule from the farmer-filing spec."""
    farmer, quote1 = _build_intake_quotation(client, "Reuse Parcel Farmer", "9222233337")
    first = client.post(f"/api/quotations/{quote1['id']}/convert-to-filing").json()
    sf1 = client.get(f"/api/scheme-files/{first['scheme_file_id']}").json()

    district_id, taluka_id, village_id = _locations(client)
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = client.get("/api/products/categories").json()[0]["products"][0]
    quote2 = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": "2026-12-08",
            "area_ha": 0.8,
            "land_district_id": district_id,
            "land_taluka_id": taluka_id,
            "land_village_id": village_id,
            "survey_gat_no": "152/2",
            "land_area_ha": 2.0,
            "lateral_size": "12mm",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Second item",
                    "quantity": 5,
                    "unit": product["unit"],
                    "rate_paise": 2000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()
    second = client.post(f"/api/quotations/{quote2['id']}/convert-to-filing").json()
    sf2 = client.get(f"/api/scheme-files/{second['scheme_file_id']}").json()

    assert sf2["id"] != sf1["id"]  # a separate filing for a separate application
    assert sf2["land_parcel_id"] == sf1["land_parcel_id"]  # same real plot, not duplicated
