"""A Manufacturing Company can register its per-category CML numbers
(cml_pipe/cml_lateral/cml_filter) -- previously columns that existed on
the model but were never accepted by the create/update endpoints, so they
could never actually be set. These back the BOQ table's CML No.
auto-suggestion once a row is linked to a real catalog product (its
category's `component_category` says which CML applies).

Company creation itself now only ever happens through the authorised-
manufacturer flow (max 2 per GSTIN -- see
test_manufacturer_master_and_district_restriction.py and
test_manufacturer_cap_enforcement.py), so these tests -- which are about
the CML/contact fields, not about creation -- use conftest.py's
create_manufacturing_company() test helper to get a company row to work
with, instead of the now-removed POST /api/manufacturing-companies.
"""
from conftest import create_manufacturing_company


def test_manufacturing_company_cml_numbers_round_trip(client):
    created = create_manufacturing_company(
        "CML Test Co",
        cml_pipe="CML/MH/PIPE/001",
        cml_lateral="CML/MH/LAT/002",
        cml_filter="CML/MH/FIL/003",
        gstin="27CMLTEST1Z5",
    )
    assert created["cml_pipe"] == "CML/MH/PIPE/001"
    assert created["cml_lateral"] == "CML/MH/LAT/002"
    assert created["cml_filter"] == "CML/MH/FIL/003"
    assert created["gstin"] == "27CMLTEST1Z5"


def test_manufacturing_company_extra_cml_and_contact_fields_round_trip(client):
    """Sub Main Line and Sand Filter CML numbers, plus who prepared the
    layout and the company's mobile number -- fields the reference
    recording's own Scheme Settings screen has that this one didn't yet."""
    created = create_manufacturing_company(
        "Extra Fields Test Co",
        layout_prepared_by="Rahul Patil",
        mobile="9812345670",
        cml_pipe="CML/MH/PIPE/010",
        cml_sub_main_line="CML/MH/SUBMAIN/011",
        cml_lateral="CML/MH/LAT/012",
        cml_filter="CML/MH/FIL/013",
        cml_sand_filter="CML/MH/SAND/014",
    )
    assert created["layout_prepared_by"] == "Rahul Patil"
    assert created["mobile"] == "9812345670"
    assert created["cml_sub_main_line"] == "CML/MH/SUBMAIN/011"
    assert created["cml_sand_filter"] == "CML/MH/SAND/014"

    listed = client.get("/api/manufacturing-companies").json()
    match = next(c for c in listed if c["id"] == created["id"])
    assert match["cml_sub_main_line"] == "CML/MH/SUBMAIN/011"
    assert match["cml_sand_filter"] == "CML/MH/SAND/014"
    assert match["mobile"] == "9812345670"

    updated = client.put(
        f"/api/manufacturing-companies/{created['id']}",
        json={"name": "Extra Fields Test Co", "cml_pipe": "CML/MH/PIPE/999"},
    ).json()
    assert updated["cml_pipe"] == "CML/MH/PIPE/999"
    assert updated["cml_lateral"] is None  # PUT replaces, doesn't merge -- matches the existing update semantics

    listed = client.get("/api/manufacturing-companies").json()
    match = next(c for c in listed if c["id"] == created["id"])
    assert match["cml_pipe"] == "CML/MH/PIPE/999"


def test_product_categories_expose_component_category(client):
    categories = client.get("/api/products/categories").json()
    pipe = next(c for c in categories if c["name"] == "Pipe")
    assert pipe["component_category"] == "pvc_pipe"


def test_delete_an_unused_manufacturing_company(client):
    # This is the actual escape hatch for anyone whose database already
    # has the old seed's "Jain Irrigation"/"Finolex Plasson" demo rows
    # from before that seed was removed -- deleting one that's never
    # been used anywhere should just work.
    created = create_manufacturing_company("Unused Test Co")
    resp = client.delete(f"/api/manufacturing-companies/{created['id']}")
    assert resp.status_code == 200

    listed = client.get("/api/manufacturing-companies").json()
    assert created["id"] not in {c["id"] for c in listed}


def test_cannot_delete_a_manufacturing_company_with_a_purchase_linked(client):
    company = create_manufacturing_company("In Use Test Co")
    supplier = client.post("/api/suppliers", json={"name": "In Use Test Supplier"}).json()
    client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier["id"],
            "manufacturing_company_id": company["id"],
            "bill_no": "1",
            "bill_date": "2099-04-01",
            "financial_year": "2099-00",
            "items": [],
            "component_quantities": {},
        },
    )

    resp = client.delete(f"/api/manufacturing-companies/{company['id']}")
    assert resp.status_code == 400

    listed = client.get("/api/manufacturing-companies").json()
    assert company["id"] in {c["id"] for c in listed}


def test_delete_unknown_manufacturing_company_404s(client):
    resp = client.delete("/api/manufacturing-companies/999999")
    assert resp.status_code == 404


def test_post_manufacturing_companies_no_longer_exists(client):
    """The old free-form create endpoint is gone outright -- the only way
    a NEW ManufacturingCompany is created by the app itself now is
    POST /api/businesses/{id}/authorized-manufacturers (capped, GSTIN-
    gated, from the manufacturer master)."""
    resp = client.post("/api/manufacturing-companies", json={"name": "Should Not Work Co"})
    assert resp.status_code in (404, 405)
