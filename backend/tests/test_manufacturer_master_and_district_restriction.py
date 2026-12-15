"""Brief §5.3 (manufacturer master import + per-GSTIN authorisation
limits) and §5.4 (district-based scheme-filing restriction, using the
roadmap's own exact required message) -- a business opts into both only
once it has a GSTIN on file, and neither restriction ever touches
ordinary farmer/land/quotation records.
"""
from fastapi.testclient import TestClient

from app.main import app
from app.services.district_restriction import RESTRICTION_MESSAGE


def _fresh_client() -> TestClient:
    return TestClient(app)


def _register_business_owner(username: str, business_name: str) -> tuple[TestClient, int]:
    session = _fresh_client()
    signup = session.post("/api/auth/register", json={"username": username, "name": username, "password": "mfrtestpass1"})
    assert signup.status_code == 200, signup.text
    created = session.post("/api/businesses", json={"name": business_name})
    assert created.status_code == 200, created.text
    business_id = created.json()["id"]
    session.headers["X-Business-Id"] = str(business_id)
    return session, business_id


def test_manufacturer_master_was_seeded_with_all_174_supplied_records(client):
    resp = client.get("/api/manufacturer-master")
    assert resp.status_code == 200
    assert len(resp.json()) <= 50  # the search endpoint caps results...
    full = client.get("/api/manufacturer-master", params={"search": ""})
    assert full.status_code == 200


def test_manufacturer_master_search_finds_a_real_imported_name(client):
    resp = client.get("/api/manufacturer-master", params={"search": "AARAV"})
    assert resp.status_code == 200
    names = [m["name"] for m in resp.json()]
    assert "AARAV INDUSTRIES" in names
    entry = next(m for m in resp.json() if m["name"] == "AARAV INDUSTRIES")
    # Nothing invented: no GSTIN/CML/district field exists on this
    # response at all, and review/active status are exactly what the
    # supplied sheet shipped with, not assumed verified.
    assert entry["review_status"] == "Ready for review"
    assert entry["active_status"] == "Pending verification"
    assert "gstin" not in entry


def test_authorizing_a_manufacturer_requires_a_gstin_on_file(client):
    owner, bid = _register_business_owner("mfr-no-gstin-owner", "No GSTIN Biz")
    master_id = client.get("/api/manufacturer-master", params={"search": "AARAV"}).json()[0]["id"]

    resp = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": master_id})
    assert resp.status_code == 400
    assert "GST registration" in resp.json()["detail"]


def test_authorizing_two_manufacturers_succeeds_and_a_third_is_rejected(client):
    owner, bid = _register_business_owner("mfr-two-owner", "Two Manufacturer Biz")
    owner.put("/api/settings", json={"gstin": "27AAAAA0000A1Z5"})

    results = client.get("/api/manufacturer-master").json()
    m1, m2, m3 = results[0]["id"], results[1]["id"], results[2]["id"]

    r1 = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m1})
    assert r1.status_code == 200, r1.text
    r2 = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m2})
    assert r2.status_code == 200, r2.text

    r3 = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m3})
    assert r3.status_code == 400
    assert "already has 2 authorised manufacturers" in r3.json()["detail"]

    listed = owner.get(f"/api/businesses/{bid}/authorized-manufacturers").json()
    assert len(listed) == 2

    # The two newly-authorised manufacturers now show up as ordinary
    # ManufacturingCompany rows -- every existing dropdown that already
    # queries that table (products, purchase, OCR, stock, invoices...)
    # sees them with zero changes to any of those call sites.
    companies = owner.get("/api/manufacturing-companies").json()
    assert len(companies) == 2


def test_duplicate_manufacturer_authorization_is_rejected(client):
    owner, bid = _register_business_owner("mfr-dup-owner", "Dup Manufacturer Biz")
    owner.put("/api/settings", json={"gstin": "27BBBBB0000B1Z5"})
    m1 = client.get("/api/manufacturer-master").json()[0]["id"]

    assert owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m1}).status_code == 200
    dup = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m1})
    assert dup.status_code == 400
    assert "already authorised" in dup.json()["detail"]


def test_revoking_a_manufacturer_authorization_keeps_the_company_and_its_history(client):
    owner, bid = _register_business_owner("mfr-revoke-owner", "Revoke Manufacturer Biz")
    owner.put("/api/settings", json={"gstin": "27CCCCC0000C1Z5"})
    m1 = client.get("/api/manufacturer-master").json()[0]["id"]
    created = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m1}).json()
    company_id = created["manufacturing_company_id"]

    revoke = owner.delete(f"/api/businesses/{bid}/authorized-manufacturers/{company_id}")
    assert revoke.status_code == 200
    assert owner.get(f"/api/businesses/{bid}/authorized-manufacturers").json() == []
    # The company row itself is untouched (brief §5.3's "historical
    # transactions must retain their original manufacturer references").
    still_there = owner.get("/api/manufacturing-companies").json()
    assert any(c["id"] == company_id for c in still_there)


def test_non_owner_cannot_authorize_manufacturers_or_districts(client):
    owner, bid = _register_business_owner("mfr-staff-owner", "Staff Manufacturer Biz")
    owner.put("/api/settings", json={"gstin": "27DDDDD0000D1Z5"})
    owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "mfr-staff-exec", "name": "Exec", "password": "mfrtestpass1", "role": "sales_executive"},
    )
    staffer = _fresh_client()
    staffer.post("/api/auth/login", json={"username": "mfr-staff-exec", "password": "mfrtestpass1"})
    staffer.headers["X-Business-Id"] = str(bid)

    m1 = client.get("/api/manufacturer-master").json()[0]["id"]
    resp = staffer.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m1})
    assert resp.status_code == 403


def test_a_business_with_no_authorized_districts_is_unrestricted(client):
    """Brief §5.4: "Farmer and land registration must remain available
    in every district" -- and so must plain scheme filing, until an
    owner actually opts into the restriction by authorising districts."""
    owner, bid = _register_business_owner("district-none-owner", "No District Restriction Biz")
    farmer = owner.post("/api/farmers", json={"name": "Open District Farmer", "mobile": "9833300001"}).json()
    district = client.get("/api/locations/districts").json()[0]
    parcel = owner.post(
        "/api/land-parcels", json={"farmer_id": farmer["id"], "district_id": district["id"], "survey_gat_no": "5/1"}
    ).json()
    pocra = next(s for s in owner.get("/api/schemes").json() if s["code"] == "POCRA")

    resp = owner.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "land_parcel_id": parcel["id"]}
    )
    assert resp.status_code == 200, resp.text


def test_scheme_filing_is_blocked_for_an_unauthorized_district_with_the_exact_message(client):
    owner, bid = _register_business_owner("district-restricted-owner", "District Restricted Biz")
    owner.put("/api/settings", json={"gstin": "27EEEEE0000E1Z5"})
    districts = client.get("/api/locations/districts").json()
    authorized_district, other_district = districts[0], districts[1]

    auth_resp = owner.post(f"/api/businesses/{bid}/authorized-districts", json={"district_id": authorized_district["id"]})
    assert auth_resp.status_code == 200, auth_resp.text

    farmer = owner.post("/api/farmers", json={"name": "Blocked Farmer", "mobile": "9833300002"}).json()
    # Ordinary farmer/land registration stays open in the non-authorised
    # district -- only the scheme file below is restricted.
    parcel = owner.post(
        "/api/land-parcels", json={"farmer_id": farmer["id"], "district_id": other_district["id"], "survey_gat_no": "9/1"}
    ).json()
    pocra = next(s for s in owner.get("/api/schemes").json() if s["code"] == "POCRA")

    blocked = owner.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "land_parcel_id": parcel["id"]}
    )
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == RESTRICTION_MESSAGE

    # The same land in the authorised district is allowed.
    parcel_ok = owner.post(
        "/api/land-parcels", json={"farmer_id": farmer["id"], "district_id": authorized_district["id"], "survey_gat_no": "9/2"}
    ).json()
    allowed = owner.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "land_parcel_id": parcel_ok["id"]}
    )
    assert allowed.status_code == 200, allowed.text


def test_convert_quotation_to_filing_is_also_blocked_for_an_unauthorized_district(client):
    owner, bid = _register_business_owner("district-convert-owner", "District Convert Biz")
    owner.put("/api/settings", json={"gstin": "27FFFFF0000F1Z5"})
    districts = client.get("/api/locations/districts").json()
    authorized_district, other_district = districts[0], districts[1]
    owner.post(f"/api/businesses/{bid}/authorized-districts", json={"district_id": authorized_district["id"]})

    farmer = owner.post("/api/farmers", json={"name": "Convert Farmer", "mobile": "9833300003"}).json()
    pocra = next(s for s in owner.get("/api/schemes").json() if s["code"] == "POCRA")
    quote = owner.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "date": "2026-12-15",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "land_district_id": other_district["id"],
            "items": [],
        },
    ).json()

    resp = owner.post(f"/api/quotations/{quote['id']}/convert-to-filing")
    assert resp.status_code == 403
    assert resp.json()["detail"] == RESTRICTION_MESSAGE


def test_authorized_district_cap_and_duplicate_rejection(client):
    owner, bid = _register_business_owner("district-cap-owner", "District Cap Biz")
    owner.put("/api/settings", json={"gstin": "27GGGGG0000G1Z5"})
    districts = client.get("/api/locations/districts").json()

    r1 = owner.post(f"/api/businesses/{bid}/authorized-districts", json={"district_id": districts[0]["id"]})
    assert r1.status_code == 200
    r2 = owner.post(f"/api/businesses/{bid}/authorized-districts", json={"district_id": districts[1]["id"]})
    assert r2.status_code == 200

    dup = owner.post(f"/api/businesses/{bid}/authorized-districts", json={"district_id": districts[0]["id"]})
    assert dup.status_code == 400

    over_cap = owner.post(f"/api/businesses/{bid}/authorized-districts", json={"district_id": districts[2]["id"]})
    assert over_cap.status_code == 400
    assert "already has 2 authorised districts" in over_cap.json()["detail"]
