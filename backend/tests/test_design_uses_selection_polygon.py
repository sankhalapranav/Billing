"""A design linked to a DesignSelectionPolygon must generate its layout
from THAT polygon only, never the full parcel -- the exact rule
LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md states and
designs.py::generate() now implements.
"""


def _square_corners(lat0, lon0, side_deg):
    return [
        {"corner": "SW", "latitude": lat0, "longitude": lon0, "sequence": 0},
        {"corner": "SE", "latitude": lat0, "longitude": lon0 + side_deg, "sequence": 1},
        {"corner": "NE", "latitude": lat0 + side_deg, "longitude": lon0 + side_deg, "sequence": 2},
        {"corner": "NW", "latitude": lat0 + side_deg, "longitude": lon0, "sequence": 3},
    ]


def test_generate_uses_selection_polygon_area_not_full_parcel(client):
    farmer = client.post("/api/farmers", json={"name": "Selection Design Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()

    # A large (~0.02-degree-square, several hectares) parcel boundary.
    big_corners = _square_corners(19.2, 75.2, 0.02)
    parcel = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": big_corners, "boundary_source": "manual_satellite"},
    ).json()

    schemes = client.get("/api/schemes").json()
    scheme = schemes[0]
    sf = client.post(
        "/api/scheme-files",
        json={
            "farmer_id": farmer["id"],
            "land_parcel_id": parcel["id"],
            "scheme_id": scheme["id"],
            "irrigation_area_ha": parcel["area_map_ha"],
            "row_spacing_m": 3.0,
            "plant_spacing_m": 1.0,
            "irrigation_set_type": "Drip irrigation (inline)",
        },
    ).json()

    design = client.post(f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal"}).json()

    # Generating against the full parcel first, as a baseline.
    full_parcel_gen = client.post(f"/api/designs/{design['id']}/generate").json()
    assert full_parcel_gen["area_ha"] > 1.0  # the parcel is genuinely large

    # A small selection -- a 10% linear scale down from parcel's own
    # corners around their centroid, landing well inside -- roughly 1% of
    # the parcel's area.
    clat = sum(c["latitude"] for c in big_corners) / 4
    clon = sum(c["longitude"] for c in big_corners) / 4
    small_corners = [
        {"latitude": clat + 0.1 * (c["latitude"] - clat), "longitude": clon + 0.1 * (c["longitude"] - clon), "sequence": c["sequence"]}
        for c in big_corners
    ]
    selection = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Small Design Area", "corners": small_corners, "allow_overlap": False},
    ).json()
    assert selection["selected_area_ha"] < full_parcel_gen["area_ha"] * 0.05

    linked_design = client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={"orientation_mode": "horizontal", "design_selection_polygon_id": selection["id"]},
    ).json()
    assert linked_design["id"] == design["id"]  # same scheme file -> same design row, just updated

    selection_gen = client.post(f"/api/designs/{design['id']}/generate").json()

    # The generated area must now match the SELECTION's area, not the
    # full parcel's -- proving generate() switched polygons, not just
    # recorded the link without using it.
    assert abs(selection_gen["area_ha"] - selection["selected_area_ha"]) < 0.01
    assert selection_gen["area_ha"] < full_parcel_gen["area_ha"] * 0.05
    assert selection_gen["total_lateral_length_m"] < full_parcel_gen["total_lateral_length_m"]


def test_generate_rejects_selection_from_a_different_parcel(client):
    farmer_a = client.post("/api/farmers", json={"name": "Parcel A Farmer"}).json()
    parcel_a = client.post("/api/land-parcels", json={"farmer_id": farmer_a["id"]}).json()
    parcel_a = client.put(
        f"/api/land-parcels/{parcel_a['id']}/corners",
        json={"corners": _square_corners(19.3, 75.3, 0.01), "boundary_source": "manual_satellite"},
    ).json()

    farmer_b = client.post("/api/farmers", json={"name": "Parcel B Farmer"}).json()
    parcel_b = client.post("/api/land-parcels", json={"farmer_id": farmer_b["id"]}).json()
    parcel_b = client.put(
        f"/api/land-parcels/{parcel_b['id']}/corners",
        json={"corners": _square_corners(19.4, 75.4, 0.01), "boundary_source": "manual_satellite"},
    ).json()
    selection_on_b = client.post(
        f"/api/land-parcels/{parcel_b['id']}/selections",
        json={"name": "Belongs to B", "corners": _square_corners(19.4001, 75.4001, 0.005), "allow_overlap": False},
    ).json()

    schemes = client.get("/api/schemes").json()
    scheme = schemes[0]
    sf = client.post(
        "/api/scheme-files",
        json={
            "farmer_id": farmer_a["id"],
            "land_parcel_id": parcel_a["id"],
            "scheme_id": scheme["id"],
            "irrigation_area_ha": parcel_a["area_map_ha"],
            "row_spacing_m": 3.0,
            "plant_spacing_m": 1.0,
            "irrigation_set_type": "Drip irrigation (inline)",
        },
    ).json()
    design = client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={"orientation_mode": "horizontal", "design_selection_polygon_id": selection_on_b["id"]},
    ).json()

    resp = client.post(f"/api/designs/{design['id']}/generate")
    assert resp.status_code == 400
    assert "no longer exists for this parcel" in resp.json()["detail"]


def test_deleting_a_selection_linked_to_a_design_is_blocked_not_a_500(client):
    """Regression test for a real bug found via live UI testing: deleting
    a DesignSelectionPolygon that a Design.design_selection_polygon_id
    still points at raised a raw sqlite3.IntegrityError (500) instead of a
    clear error -- land_parcels.py::delete_selection must check for and
    refuse this, not rely on the FK constraint to fail loudly."""
    farmer = client.post("/api/farmers", json={"name": "Delete Blocked Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()
    parcel = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": _square_corners(19.5, 75.5, 0.01), "boundary_source": "manual_satellite"},
    ).json()
    selection = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Linked Selection", "corners": _square_corners(19.5001, 75.5001, 0.005), "allow_overlap": False},
    ).json()

    schemes = client.get("/api/schemes").json()
    sf = client.post(
        "/api/scheme-files",
        json={
            "farmer_id": farmer["id"],
            "land_parcel_id": parcel["id"],
            "scheme_id": schemes[0]["id"],
            "irrigation_area_ha": parcel["area_map_ha"],
            "row_spacing_m": 3.0,
            "plant_spacing_m": 1.0,
            "irrigation_set_type": "Drip irrigation (inline)",
        },
    ).json()
    client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={"orientation_mode": "horizontal", "design_selection_polygon_id": selection["id"]},
    )

    resp = client.delete(f"/api/land-parcels/{parcel['id']}/selections/{selection['id']}")
    assert resp.status_code == 400, resp.text
    assert "used by" in resp.json()["detail"]

    # Still there -- confirm the blocked delete didn't partially apply.
    listing = client.get(f"/api/land-parcels/{parcel['id']}/selections").json()
    assert any(s["id"] == selection["id"] for s in listing["selections"])

    # Unlinking the design, THEN deleting, must succeed.
    client.post(f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal", "design_selection_polygon_id": None})
    resp2 = client.delete(f"/api/land-parcels/{parcel['id']}/selections/{selection['id']}")
    assert resp2.status_code == 200
