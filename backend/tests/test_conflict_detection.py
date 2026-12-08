"""An offline-queued PUT was built against whatever the client last
loaded, which can be stale by the time it actually syncs if another
device saved its own edit meanwhile -- update_farmer and update_quotation
refuse to silently overwrite that newer save, returning 409 with the
current record instead (app/services/conflict.py), so the frontend can
flag it for a human to look at rather than lose an edit with no trace.
"""


def test_farmer_update_with_stale_expected_updated_at_is_rejected(client):
    farmer = client.post("/api/farmers", json={"name": "Conflict Farmer", "mobile": "9822200001"}).json()
    stale_updated_at = farmer["updated_at"]

    # Someone else's save lands first.
    client.put(f"/api/farmers/{farmer['id']}", json={"name": "Changed By Someone Else", "mobile": "9822200001"})

    resp = client.put(
        f"/api/farmers/{farmer['id']}",
        json={"name": "My Offline Edit", "mobile": "9822200001"},
        params={"expected_updated_at": stale_updated_at},
    )
    assert resp.status_code == 409
    body = resp.json()["detail"]
    assert body["current"]["name"] == "Changed By Someone Else"

    # The conflicting edit never applied.
    assert client.get(f"/api/farmers/{farmer['id']}").json()["name"] == "Changed By Someone Else"


def test_farmer_update_with_matching_expected_updated_at_succeeds(client):
    farmer = client.post("/api/farmers", json={"name": "No Conflict Farmer", "mobile": "9822200002"}).json()
    resp = client.put(
        f"/api/farmers/{farmer['id']}",
        json={"name": "Updated Cleanly", "mobile": "9822200002"},
        params={"expected_updated_at": farmer["updated_at"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["name"] == "Updated Cleanly"


def test_farmer_update_with_no_expected_updated_at_behaves_as_before(client):
    farmer = client.post("/api/farmers", json={"name": "Plain Online Farmer", "mobile": "9822200003"}).json()
    client.put(f"/api/farmers/{farmer['id']}", json={"name": "First Edit", "mobile": "9822200003"})
    resp = client.put(f"/api/farmers/{farmer['id']}", json={"name": "Second Edit", "mobile": "9822200003"})
    assert resp.status_code == 200, resp.text


def test_quotation_update_with_stale_expected_updated_at_is_rejected(client):
    farmer = client.post("/api/farmers", json={"name": "Quote Conflict Farmer", "mobile": "9822200004"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-12-08",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [],
        },
    ).json()
    stale_updated_at = quote["updated_at"]

    base_payload = {
        "farmer_id": farmer["id"],
        "date": "2026-12-08",
        "cgst_pct": 2.5,
        "sgst_pct": 2.5,
        "subsidy_pct": 0,
        "items": [],
    }
    client.put(f"/api/quotations/{quote['id']}", json={**base_payload, "subsidy_pct": 10})

    resp = client.put(
        f"/api/quotations/{quote['id']}",
        json={**base_payload, "subsidy_pct": 20},
        params={"expected_updated_at": stale_updated_at},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"]["current"]["subsidy_pct"] == 10
