"""The location master only ships a starter subset of Maharashtra's
talukas/villages (see app/seed.py's own docstring) -- POST
/api/locations/{districts,talukas,villages} exists so a real filing
isn't blocked on a district/taluka/village this build never had data
for. These should be idempotent (get-or-create by name within the
parent), since two operators adding "the same" village independently
must never create two rows for it.
"""


def test_all_36_maharashtra_districts_are_seeded(client):
    resp = client.get("/api/locations/districts")
    assert resp.status_code == 200
    names = {d["name_en"] for d in resp.json()}
    assert len(resp.json()) == 36
    # Spot-check a few, including the 2023/2024 official renames.
    assert "Pune" in names
    assert "Chhatrapati Sambhajinagar" in names
    assert "Dharashiv" in names
    assert "Ahilyanagar" in names


def test_create_taluka_for_a_district_with_none_seeded(client):
    districts = client.get("/api/locations/districts").json()
    thane = next(d for d in districts if d["name_en"] == "Thane")
    assert client.get(f"/api/locations/talukas?district_id={thane['id']}").json() == []

    resp = client.post(
        "/api/locations/talukas",
        json={"district_id": thane["id"], "name_en": "Kalyan", "name_mr": "कल्याण"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name_en"] == "Kalyan"
    assert body["district_id"] == thane["id"]

    listed = client.get(f"/api/locations/talukas?district_id={thane['id']}").json()
    assert [t["name_en"] for t in listed] == ["Kalyan"]


def test_create_village_is_idempotent_by_name_within_taluka(client):
    districts = client.get("/api/locations/districts").json()
    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    talukas = client.get(f"/api/locations/talukas?district_id={jalgaon['id']}").json()
    jamner = next(t for t in talukas if t["name_en"] == "Jamner")

    first = client.post(
        "/api/locations/villages",
        json={"taluka_id": jamner["id"], "name_en": "Shirsoli", "name_mr": "शिरसोली"},
    )
    assert first.status_code == 200
    second = client.post(
        "/api/locations/villages",
        json={"taluka_id": jamner["id"], "name_en": "Shirsoli", "name_mr": "शिरसोली"},
    )
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]

    villages = client.get(f"/api/locations/villages?taluka_id={jamner['id']}").json()
    assert [v["name_en"] for v in villages].count("Shirsoli") == 1


def test_create_taluka_for_unknown_district_404s(client):
    resp = client.post(
        "/api/locations/talukas",
        json={"district_id": 999999, "name_en": "X", "name_mr": "X"},
    )
    assert resp.status_code == 404


def test_create_village_for_unknown_taluka_404s(client):
    resp = client.post(
        "/api/locations/villages",
        json={"taluka_id": 999999, "name_en": "X", "name_mr": "X"},
    )
    assert resp.status_code == 404
