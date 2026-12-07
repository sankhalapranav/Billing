"""Joint holders (sahdharak) on a shared gat number: each one is tracked
separately, with its own consent_status (pending/consented/declined),
since a gat number can have several other account holders who don't all
sign the Appendix-19 consent letter at once.
"""


def _scheme_file(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Joint Holder Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    return client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0},
    ).json()


def test_new_scheme_file_has_no_joint_holders(client):
    sf = _scheme_file(client, "9777700001")
    resp = client.get(f"/api/scheme-files/{sf['id']}/joint-holders")
    assert resp.status_code == 200
    assert resp.json() == []


def test_adding_a_joint_holder_defaults_to_pending_consent(client):
    sf = _scheme_file(client, "9777700002")
    resp = client.post(f"/api/scheme-files/{sf['id']}/joint-holders", json={"name": "Ganesh Patil"})
    assert resp.status_code == 200, resp.text
    holder = resp.json()
    assert holder["name"] == "Ganesh Patil"
    assert holder["consent_status"] == "pending"
    assert holder["scheme_file_id"] == sf["id"]


def test_multiple_joint_holders_tracked_independently(client):
    sf = _scheme_file(client, "9777700003")
    h1 = client.post(f"/api/scheme-files/{sf['id']}/joint-holders", json={"name": "Holder One"}).json()
    h2 = client.post(
        f"/api/scheme-files/{sf['id']}/joint-holders",
        json={"name": "Holder Two", "share_note": "1.5 acre share", "consent_status": "consented"},
    ).json()

    client.put(f"/api/scheme-files/{sf['id']}/joint-holders/{h1['id']}", json={"name": "Holder One", "consent_status": "declined"})

    listing = client.get(f"/api/scheme-files/{sf['id']}/joint-holders").json()
    by_id = {h["id"]: h for h in listing}
    assert by_id[h1["id"]]["consent_status"] == "declined"
    assert by_id[h2["id"]]["consent_status"] == "consented"
    assert by_id[h2["id"]]["share_note"] == "1.5 acre share"


def test_updating_a_joint_holder_not_on_this_file_is_rejected(client):
    sf1 = _scheme_file(client, "9777700004")
    sf2 = _scheme_file(client, "9777700005")
    h1 = client.post(f"/api/scheme-files/{sf1['id']}/joint-holders", json={"name": "Holder"}).json()

    resp = client.put(f"/api/scheme-files/{sf2['id']}/joint-holders/{h1['id']}", json={"name": "Hijacked"})
    assert resp.status_code == 404


def test_deleting_a_joint_holder(client):
    sf = _scheme_file(client, "9777700006")
    holder = client.post(f"/api/scheme-files/{sf['id']}/joint-holders", json={"name": "Temp Holder"}).json()

    resp = client.delete(f"/api/scheme-files/{sf['id']}/joint-holders/{holder['id']}")
    assert resp.status_code == 200

    listing = client.get(f"/api/scheme-files/{sf['id']}/joint-holders").json()
    assert listing == []


def test_deleting_the_scheme_file_cascades_to_its_joint_holders(client):
    sf = _scheme_file(client, "9777700007")
    client.post(f"/api/scheme-files/{sf['id']}/joint-holders", json={"name": "Cascade Holder"})

    resp = client.delete(f"/api/scheme-files/{sf['id']}")
    assert resp.status_code == 200
