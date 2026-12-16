"""Boundary plausibility validation -- see app/services/boundary_validation.py
and land_parcels.py::set_corners. Covers Task 2's explicit asks:
coordinate-order (lat/lon swap) errors, incorrect corner placement
(self-intersection), and area-mismatch-vs-7/12 confirmation gating.
"""
import pytest

from app.services.boundary_validation import (
    BoundaryValidationError,
    validate_boundary_corners,
)


def _square(lat0=19.0, lon0=75.0, d=0.003):
    return [
        {"corner": "SW", "latitude": lat0, "longitude": lon0, "sequence": 0},
        {"corner": "SE", "latitude": lat0, "longitude": lon0 + d, "sequence": 1},
        {"corner": "NE", "latitude": lat0 + d, "longitude": lon0 + d, "sequence": 2},
        {"corner": "NW", "latitude": lat0 + d, "longitude": lon0, "sequence": 3},
    ]


def test_valid_maharashtra_square_has_no_warnings():
    result = validate_boundary_corners(_square())
    assert result.warnings == []
    assert result.area_ha is not None and result.area_ha > 0


def test_invalid_latitude_longitude_rejected():
    bad = [
        {"corner": "A", "latitude": 190.0, "longitude": 75.0, "sequence": 0},
        {"corner": "B", "latitude": 19.0, "longitude": 75.001, "sequence": 1},
        {"corner": "C", "latitude": 19.001, "longitude": 75.001, "sequence": 2},
    ]
    with pytest.raises(BoundaryValidationError, match="not a valid latitude/longitude"):
        validate_boundary_corners(bad)


def test_swapped_lat_lon_flagged_as_warning_not_rejected():
    # Same square, but every corner's lat/lon are swapped (75ish, 19ish
    # instead of 19ish, 75ish) -- a classic data-entry mistake.
    swapped = [
        {"corner": c["corner"], "latitude": c["longitude"], "longitude": c["latitude"], "sequence": c["sequence"]}
        for c in _square()
    ]
    result = validate_boundary_corners(swapped)
    assert any(w.code == "possible_coordinate_swap" for w in result.warnings)


def test_self_intersecting_bowtie_rejected():
    # Corners listed out of order around the ring (NW, SE, NE, SW instead
    # of a consistent winding) cross over each other -- a bowtie.
    sq = _square()
    bowtie = [sq[0], sq[2], sq[1], sq[3]]
    with pytest.raises(BoundaryValidationError, match="self-intersecting"):
        validate_boundary_corners(bowtie)


def test_implausibly_large_area_flagged():
    huge = _square(d=1.0)  # roughly 111km x 111km -- not a real farm plot
    result = validate_boundary_corners(huge)
    assert any(w.code == "implausibly_large" for w in result.warnings)


def test_implausibly_displaced_corner_flagged():
    sq = _square()
    # Drag one corner ~50km away from the rest.
    sq[2] = {**sq[2], "latitude": sq[2]["latitude"] + 0.5}
    result = validate_boundary_corners(sq)
    assert any(w.code == "implausibly_displaced" for w in result.warnings)


def test_fewer_than_3_corners_skips_all_checks():
    result = validate_boundary_corners(_square()[:2])
    assert result.warnings == []
    assert result.area_ha is None


# ---- Integration: the actual /corners endpoint's confirmation gate ----


def test_area_mismatch_requires_confirmation_then_succeeds(client):
    farmer = client.post("/api/farmers", json={"name": "Mismatch Test Farmer"}).json()
    parcel = client.post(
        "/api/land-parcels", json={"farmer_id": farmer["id"], "area_712_ha": 1.5}
    ).json()

    # ~333m x 315m square -- roughly 10.5 ha, wildly different from the
    # recorded 1.5 ha 7/12 figure (>500% off).
    big_square = _square(lat0=19.2, lon0=75.2, d=0.003)

    rejected = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": big_square, "boundary_source": "manual_satellite"},
    )
    assert rejected.status_code == 409, rejected.text
    body = rejected.json()["detail"]
    assert body["code"] == "area_mismatch_confirmation_required"
    assert "%" in body["message"] and "ha" in body["message"]
    assert body["area_712_ha"] == 1.5
    assert body["area_map_ha"] > 9.0
    assert body["diff_pct"] > 100

    # Nothing was written -- confirm the parcel still has no corners/area.
    unchanged = client.get(f"/api/land-parcels/{parcel['id']}/geometry").json()
    assert unchanged["status"] == "insufficient_points"

    confirmed = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": big_square, "boundary_source": "manual_satellite", "confirm_area_mismatch": True},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["area_map_ha"] > 9.0


def test_area_within_threshold_needs_no_confirmation(client):
    farmer = client.post("/api/farmers", json={"name": "Close Enough Farmer"}).json()
    parcel = client.post(
        "/api/land-parcels", json={"farmer_id": farmer["id"], "area_712_ha": 1.21}
    ).json()
    # The same real rectangle used in test_reference_numbers.py, ~1.21 ha.
    corners = [
        {"corner": "NW", "latitude": 20.81021, "longitude": 75.70950, "sequence": 0},
        {"corner": "NE", "latitude": 20.81020434953863, "longitude": 75.71086458339855, "sequence": 1},
        {"corner": "SE", "latitude": 20.809434500497847, "longitude": 75.71086097433886, "sequence": 2},
        {"corner": "SW", "latitude": 20.809440150731284, "longitude": 75.70949639786689, "sequence": 3},
    ]
    resp = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": corners, "boundary_source": "manual_satellite"},
    )
    assert resp.status_code == 200, resp.text


def test_self_intersecting_corners_rejected_via_endpoint(client):
    farmer = client.post("/api/farmers", json={"name": "Bowtie Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()
    sq = _square(lat0=19.5, lon0=75.5)
    bowtie = [sq[0], sq[2], sq[1], sq[3]]
    resp = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": bowtie, "boundary_source": "manual_satellite"},
    )
    assert resp.status_code == 400
    assert "self-intersecting" in resp.json()["detail"]


def test_boundary_warnings_surfaced_on_successful_save(client):
    farmer = client.post("/api/farmers", json={"name": "Warning Surface Farmer"}).json()
    parcel = client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()
    huge = _square(lat0=19.6, lon0=75.6, d=1.0)
    resp = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={"corners": huge, "boundary_source": "manual_satellite"},
    )
    assert resp.status_code == 200, resp.text
    assert any("implausibly large" in w.lower() for w in resp.json()["boundary_warnings"])
