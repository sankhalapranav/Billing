"""Boundary provenance (source/verification-status/retrieved-at) and the
original-boundary lock -- closes two gaps PHASE_A_REPOSITORY_AUDIT.md
found: LandParcel carried no record of where its corners came from, and
nothing protected a fetched/surveyed boundary from an accidental re-tap.
"""


def _make_parcel(client):
    farmer = client.post("/api/farmers", json={"name": "Provenance Test Farmer"}).json()
    return client.post("/api/land-parcels", json={"farmer_id": farmer["id"]}).json()


def test_set_corners_records_provenance(client):
    parcel = _make_parcel(client)
    corners = [
        {"corner": "SW", "latitude": 19.0, "longitude": 75.0, "sequence": 0},
        {"corner": "SE", "latitude": 19.0, "longitude": 75.001, "sequence": 1},
        {"corner": "NE", "latitude": 19.001, "longitude": 75.001, "sequence": 2},
        {"corner": "NW", "latitude": 19.001, "longitude": 75.0, "sequence": 3},
    ]
    resp = client.put(
        f"/api/land-parcels/{parcel['id']}/corners",
        json={
            "corners": corners,
            "boundary_source": "legiscore_lookup",
            "boundary_verification_status": "unverified_lookup",
            "boundary_provider_name": "legiscore",
        },
    )
    assert resp.status_code == 200
    saved = resp.json()
    assert saved["boundary_source"] == "legiscore_lookup"
    assert saved["boundary_verification_status"] == "unverified_lookup"
    assert saved["boundary_provider_name"] == "legiscore"
    assert saved["boundary_retrieved_at"] is not None
    assert saved["original_boundary_locked"] is False


def test_lock_prevents_overwrite_until_unlocked(client):
    parcel = _make_parcel(client)
    corners = [
        {"corner": "SW", "latitude": 19.0, "longitude": 75.0, "sequence": 0},
        {"corner": "SE", "latitude": 19.0, "longitude": 75.001, "sequence": 1},
        {"corner": "NE", "latitude": 19.001, "longitude": 75.001, "sequence": 2},
        {"corner": "NW", "latitude": 19.001, "longitude": 75.0, "sequence": 3},
    ]
    client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": corners, "boundary_source": "manual_satellite"})

    locked = client.post(f"/api/land-parcels/{parcel['id']}/lock-boundary")
    assert locked.status_code == 200
    assert locked.json()["original_boundary_locked"] is True

    blocked = client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": corners})
    assert blocked.status_code == 400
    assert "locked" in blocked.json()["detail"]

    unlocked = client.post(f"/api/land-parcels/{parcel['id']}/unlock-boundary")
    assert unlocked.status_code == 200
    assert unlocked.json()["original_boundary_locked"] is False

    allowed = client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": corners})
    assert allowed.status_code == 200
