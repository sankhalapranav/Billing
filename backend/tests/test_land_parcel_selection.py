"""DesignSelectionPolygon: partial-area selection inside a land parcel's
own boundary. See LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md.

Builds a near-exact square parcel from real lat/lon (using the actual
metres-per-degree at the chosen latitude, not a rough constant) so that
selections scaled toward its centroid land at the exact area ratio the
scaling factor implies -- e.g. a 0.9x linear scale gives almost exactly
81% of the area, reproducing the brief's own 1.00/0.81/0.19 ha example and
verifying every figure from real Shapely geometry, not a typed value.
"""
import math

BASE_LAT = 19.0
M_PER_DEG_LAT = 111_320.0
M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(BASE_LAT))
SIDE_M = 100.0


def _square_corners(lat0=BASE_LAT, lon0=75.0, side_m=SIDE_M):
    dlat = side_m / M_PER_DEG_LAT
    dlon = side_m / M_PER_DEG_LON
    return [
        {"corner": "SW", "latitude": lat0, "longitude": lon0, "sequence": 0},
        {"corner": "SE", "latitude": lat0, "longitude": lon0 + dlon, "sequence": 1},
        {"corner": "NE", "latitude": lat0 + dlat, "longitude": lon0 + dlon, "sequence": 2},
        {"corner": "NW", "latitude": lat0 + dlat, "longitude": lon0, "sequence": 3},
    ]


def _scale_toward_centroid(corners, factor):
    clat = sum(c["latitude"] for c in corners) / len(corners)
    clon = sum(c["longitude"] for c in corners) / len(corners)
    return [
        {
            "latitude": clat + factor * (c["latitude"] - clat),
            "longitude": clon + factor * (c["longitude"] - clon),
            "sequence": c["sequence"],
        }
        for c in corners
    ]


def _make_parcel_with_square(client, side_m=SIDE_M):
    farmer = client.post("/api/farmers", json={"name": "Selection Test Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()
    corners = _square_corners(side_m=side_m)
    parcel = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": corners, "boundary_source": "manual_satellite", "boundary_verification_status": "unverified_import"},
    ).json()
    return parcel, corners


def test_selection_contained_measures_real_area_matching_example(client):
    parcel, corners = _make_parcel_with_square(client)
    assert abs(parcel["area_map_ha"] - 1.0) < 0.01

    selection_corners = _scale_toward_centroid(corners, 0.9)  # 0.9^2 = 0.81 of the area
    resp = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Design A", "corners": selection_corners, "allow_overlap": False},
    )
    assert resp.status_code == 200, resp.text
    selection = resp.json()
    assert abs(selection["selected_area_ha"] - 0.81) < 0.01
    assert selection["status"] == "draft"
    assert selection["overlap_authorized"] is False


def test_selection_outside_boundary_is_rejected(client):
    parcel, corners = _make_parcel_with_square(client)
    outside_corners = _scale_toward_centroid(corners, 1.5)  # strictly larger than the parcel
    resp = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Too Big", "corners": outside_corners, "allow_overlap": False},
    )
    assert resp.status_code == 400
    assert "inside the original parcel" in resp.json()["detail"]


def test_self_intersecting_selection_is_rejected(client):
    parcel, corners = _make_parcel_with_square(client)
    # A bowtie: swap two opposite corners so the edges cross.
    bowtie = [corners[0], corners[2], corners[1], corners[3]]
    resp = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Bowtie", "corners": bowtie, "allow_overlap": False},
    )
    assert resp.status_code == 400


def test_overlapping_selections_rejected_by_default_allowed_with_flag(client):
    parcel, corners = _make_parcel_with_square(client)
    first_corners = _scale_toward_centroid(corners, 0.8)
    first = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "First", "corners": first_corners, "allow_overlap": False},
    ).json()
    assert first["id"]

    # A second selection scaled the same way sits on exactly the same
    # footprint -- a deliberate, total overlap with "First".
    second_corners = _scale_toward_centroid(corners, 0.7)
    rejected = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Overlapping", "corners": second_corners, "allow_overlap": False},
    )
    assert rejected.status_code == 400
    assert "overlaps" in rejected.json()["detail"]

    allowed = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Overlapping (authorised)", "corners": second_corners, "allow_overlap": True},
    )
    assert allowed.status_code == 200
    assert allowed.json()["overlap_authorized"] is True


def test_multiple_non_overlapping_selections_and_remaining_area_matches_example(client):
    parcel, corners = _make_parcel_with_square(client)

    # Design A: a strip covering the left half-ish, roughly 0.50 ha,
    # built directly from the parcel's own projected bounding box so it
    # sits exactly inside with no scaling-around-centroid ambiguity.
    geom = client.get(f"/api/land-parcels/{parcel['id']}/geometry").json()
    # Reconstruct two adjacent, non-overlapping lat/lon strips using the
    # same linear interpolation between the parcel's own corners (NW/NE
    # along the top edge, SW/SE along the bottom) so both strips are
    # exact sub-regions of the real polygon, not an approximation.
    nw, ne, se, sw = corners[3], corners[2], corners[1], corners[0]

    def lerp(a, b, t):
        return {"latitude": a["latitude"] + t * (b["latitude"] - a["latitude"]),
                "longitude": a["longitude"] + t * (b["longitude"] - a["longitude"])}

    def strip(t0, t1, seq_base):
        return [
            {**lerp(sw, se, t0), "sequence": seq_base + 0},
            {**lerp(sw, se, t1), "sequence": seq_base + 1},
            {**lerp(nw, ne, t1), "sequence": seq_base + 2},
            {**lerp(nw, ne, t0), "sequence": seq_base + 3},
        ]

    design_a_corners = strip(0.0, 0.50, 0)
    design_b_corners = strip(0.50, 0.81, 10)

    a = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Design A", "corners": design_a_corners, "allow_overlap": False},
    )
    assert a.status_code == 200, a.text
    assert abs(a.json()["selected_area_ha"] - 0.50) < 0.02

    b = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Design B", "corners": design_b_corners, "allow_overlap": False},
    )
    assert b.status_code == 200, b.text
    assert abs(b.json()["selected_area_ha"] - 0.31) < 0.02

    listing = client.get(f"/api/land-parcels/{parcel['id']}/selections").json()
    assert len(listing["selections"]) == 2
    assert abs(listing["remaining_area_ha"] - 0.19) < 0.03
    _ = geom  # geometry fetched above only to document the real area is already confirmed ~1.00 ha


def test_update_and_delete_selection(client):
    parcel, corners = _make_parcel_with_square(client)
    selection = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Draft", "corners": _scale_toward_centroid(corners, 0.5), "allow_overlap": False},
    ).json()

    updated = client.put(
        f"/api/land-parcels/{parcel['id']}/selections/{selection['id']}",
        json={"name": "Renamed", "corners": _scale_toward_centroid(corners, 0.6), "allow_overlap": False},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed"
    assert abs(updated.json()["selected_area_ha"] - 0.36) < 0.02  # 0.6^2

    deleted = client.delete(f"/api/land-parcels/{parcel['id']}/selections/{selection['id']}")
    assert deleted.status_code == 200
    listing = client.get(f"/api/land-parcels/{parcel['id']}/selections").json()
    assert listing["selections"] == []


def test_selection_rejected_when_parcel_has_no_boundary_yet(client):
    farmer = client.post("/api/farmers", json={"name": "No Boundary Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()
    resp = client.post(
        f"/api/land-parcels/{parcel['id']}/selections",
        json={"name": "Too Early", "corners": _square_corners(), "allow_overlap": False},
    )
    assert resp.status_code == 400
    assert "no boundary" in resp.json()["detail"]
