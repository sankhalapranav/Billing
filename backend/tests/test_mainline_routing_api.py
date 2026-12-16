"""Integration tests: /designs/{id}/generate persists a real mainline
once a water source has been placed, and leaves it out otherwise
(default water_source_x_m/y_m is (0, 0), a real point in this local
metric frame, not "unset" -- water_source_set is the only honest
signal). Also checks the BOQ "use calculated" path picks up the real
mainline length instead of the old hardcoded 0.0.
"""


def _square_corners(lat0, lon0, side_deg):
    return [
        {"corner": "SW", "latitude": lat0, "longitude": lon0, "sequence": 0},
        {"corner": "SE", "latitude": lat0, "longitude": lon0 + side_deg, "sequence": 1},
        {"corner": "NE", "latitude": lat0 + side_deg, "longitude": lon0 + side_deg, "sequence": 2},
        {"corner": "NW", "latitude": lat0 + side_deg, "longitude": lon0, "sequence": 3},
    ]


def _make_scheme_file(client, lat0=19.6, lon0=75.6, side_deg=0.01):
    farmer = client.post("/api/farmers", json={"name": "Mainline Test Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()
    parcel = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": _square_corners(lat0, lon0, side_deg), "boundary_source": "manual_satellite"},
    ).json()
    scheme = client.get("/api/schemes").json()[0]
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
    return sf


def test_generate_has_no_mainline_until_a_water_source_is_placed(client):
    sf = _make_scheme_file(client)
    design = client.post(f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal"}).json()

    gen = client.post(f"/api/designs/{design['id']}/generate").json()

    assert gen["mainline_count"] == 0
    assert gen["mainlines"] == []
    assert gen["total_mainline_length_m"] == 0.0

    restored = client.get(f"/api/designs/{design['id']}").json()
    assert restored["mainlines"] == []
    assert restored["water_source_set"] is False


def test_generate_routes_a_real_mainline_once_water_source_is_set(client):
    sf = _make_scheme_file(client)
    design = client.post(f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal", "submain_count": 1}).json()

    # Laterals/submains are stored in the field's own local UTM frame (the
    # same large-number metric frame project_corners() produces, NOT small
    # offsets from (0, 0)) -- learn one of its real corners from a baseline
    # generate, then place the water source a real 20m outside it, rather
    # than guessing coordinates in the wrong frame.
    baseline = client.post(f"/api/designs/{design['id']}/generate").json()
    all_x = [p[0] for sm in baseline["submains"] for p in sm["points"]] or [p[0] for lt in baseline["laterals"] for p in lt["points"]]
    all_y = [p[1] for sm in baseline["submains"] for p in sm["points"]] or [p[1] for lt in baseline["laterals"] for p in lt["points"]]
    water_source_x = min(all_x) - 20.0
    water_source_y = sum(all_y) / len(all_y)

    design = client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={
            "orientation_mode": "horizontal",
            "submain_count": 1,
            "water_source_set": True,
            "water_source_x_m": water_source_x,
            "water_source_y_m": water_source_y,
        },
    ).json()
    assert design["water_source_set"] is True

    gen = client.post(f"/api/designs/{design['id']}/generate").json()

    assert gen["submain_count"] >= 1
    assert gen["mainline_count"] >= 1
    assert gen["total_mainline_length_m"] > 0
    # Sanity: the water source sits ~20m outside the field's own edge, so a
    # straight nearest-point hop to the (single) submain can't be more than
    # a few tens of metres -- catches a frame/unit mix-up that would
    # otherwise silently produce a mainline thousands of kilometres long.
    assert gen["total_mainline_length_m"] < 200

    restored = client.get(f"/api/designs/{design['id']}").json()
    assert len(restored["mainlines"]) == gen["mainline_count"]
    assert restored["water_source_x_m"] == water_source_x
    assert restored["water_source_y_m"] == water_source_y


def test_use_calculated_boq_reflects_real_mainline_length_not_hardcoded_zero(client):
    sf = _make_scheme_file(client)
    design = client.post(f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal", "submain_count": 2}).json()
    baseline = client.post(f"/api/designs/{design['id']}/generate").json()
    all_x = [p[0] for sm in baseline["submains"] for p in sm["points"]]
    all_y = [p[1] for sm in baseline["submains"] for p in sm["points"]]

    design = client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={
            "orientation_mode": "horizontal",
            "submain_count": 2,
            "water_source_set": True,
            "water_source_x_m": min(all_x) - 30.0,
            "water_source_y_m": sum(all_y) / len(all_y),
        },
    ).json()
    gen = client.post(f"/api/designs/{design['id']}/generate").json()
    assert gen["total_mainline_length_m"] > 0

    boq = client.post(f"/api/scheme-files/{sf['id']}/boq/use-calculated").json()
    mainline_row = next(r for r in boq if r["name"] == "Main Line 1")
    assert mainline_row["quantity"] == round(gen["total_mainline_length_m"], 1)
    assert mainline_row["quantity"] > 0


def test_unplacing_water_source_removes_the_mainline_on_regenerate(client):
    sf = _make_scheme_file(client)
    design = client.post(f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal"}).json()
    baseline = client.post(f"/api/designs/{design['id']}/generate").json()
    all_x = [p[0] for sm in baseline["submains"] for p in sm["points"]]
    all_y = [p[1] for sm in baseline["submains"] for p in sm["points"]]

    design = client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={
            "orientation_mode": "horizontal",
            "water_source_set": True,
            "water_source_x_m": min(all_x) - 20.0,
            "water_source_y_m": sum(all_y) / len(all_y),
        },
    ).json()
    gen = client.post(f"/api/designs/{design['id']}/generate").json()
    assert gen["mainline_count"] >= 1

    client.post(
        f"/api/scheme-files/{sf['id']}/design",
        json={"orientation_mode": "horizontal", "water_source_set": False},
    )
    gen2 = client.post(f"/api/designs/{design['id']}/generate").json()
    assert gen2["mainline_count"] == 0
    assert gen2["mainlines"] == []
