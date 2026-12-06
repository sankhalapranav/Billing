"""Manual status-advance buttons: once a filing has its pre-sanction, the
shop moves it through set_installed -> subsidy_claimed -> subsidy_received
on its own, one button click per stage -- never automatically. Each click
is a POST to /scheme-files/{id}/advance/{target_status}, and only the exact
next stage after the file's current one is ever accepted.
"""
from datetime import date


def _build_scheme_file(client):
    farmer = client.post("/api/farmers", json={"name": "Status Advance Farmer", "mobile": "9555555555"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    return client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0},
    ).json()


def _record_presanction(client, sf):
    today = date.today().isoformat()
    return client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00042", "presanction_date": today},
    ).json()


def test_cannot_advance_before_presanction(client):
    sf = _build_scheme_file(client)
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    assert resp.status_code == 400


def test_advancing_through_the_full_pipeline(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    assert sf["status"] == "presanction_received"

    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    assert resp.status_code == 200, resp.text
    sf = resp.json()
    assert sf["status"] == "set_installed"
    assert sf["set_installed_date"] == date.today().isoformat()

    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={"date": "2026-01-15"})
    assert resp.status_code == 200
    sf = resp.json()
    assert sf["status"] == "subsidy_claimed"
    assert sf["subsidy_claimed_date"] == "2026-01-15"

    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_received", json={})
    assert resp.status_code == 200
    sf = resp.json()
    assert sf["status"] == "subsidy_received"
    assert sf["subsidy_received_date"] == date.today().isoformat()


def test_cannot_skip_a_stage(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={})
    assert resp.status_code == 400


def test_cannot_go_backwards_or_repeat(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    sf = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={}).json()
    assert sf["status"] == "set_installed"

    # Clicking the same button again (no-op double click) is rejected...
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    assert resp.status_code == 400
    # ...and so is moving backwards.
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_received", json={})
    assert resp.status_code == 400


def test_unknown_target_status_rejected(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/presanction_received", json={})
    assert resp.status_code == 400
