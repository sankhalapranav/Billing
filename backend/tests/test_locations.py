"""The location master is now the full Maharashtra district/taluka/village
list (see app/seed.py's own docstring for where it comes from and why
some taluka Marathi names fall back to English). POST
/api/locations/{districts,talukas,villages} still exists as the escape
hatch for anything hyper-local that dataset doesn't have, and now also
doubles as the way to fix a fallback name in place -- these should be
idempotent (get-or-create by name within the parent), since two
operators adding "the same" village independently must never create two
rows for it.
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


def test_full_taluka_and_village_master_is_seeded(client):
    districts = client.get("/api/locations/districts").json()
    thane = next(d for d in districts if d["name_en"] == "Thane")
    talukas = client.get(f"/api/locations/talukas?district_id={thane['id']}").json()
    # Real Thane district talukas, not a hand-picked demo subset.
    assert {"Kalyan", "Bhiwandi", "Ambarnath"} <= {t["name_en"] for t in talukas}

    kalyan = next(t for t in talukas if t["name_en"] == "Kalyan")
    villages = client.get(f"/api/locations/villages?taluka_id={kalyan['id']}").json()
    assert len(villages) > 20  # a real taluka has dozens of villages, not a handful

    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    j_talukas = client.get(f"/api/locations/talukas?district_id={jalgaon['id']}").json()
    jamner = next(t for t in j_talukas if t["name_en"] == "Jamner")
    j_villages = client.get(f"/api/locations/villages?taluka_id={jamner['id']}").json()
    assert len(j_villages) > 100
    assert "Waghari" in {v["name_en"] for v in j_villages}


def test_create_a_genuinely_new_taluka(client):
    districts = client.get("/api/locations/districts").json()
    thane = next(d for d in districts if d["name_en"] == "Thane")

    resp = client.post(
        "/api/locations/talukas",
        json={"district_id": thane["id"], "name_en": "Test Taluka XYZ", "name_mr": "टेस्ट तालुका"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name_en"] == "Test Taluka XYZ"
    assert body["district_id"] == thane["id"]

    listed = client.get(f"/api/locations/talukas?district_id={thane['id']}").json()
    assert [t["name_en"] for t in listed].count("Test Taluka XYZ") == 1


def test_readding_a_taluka_with_the_real_marathi_name_upgrades_the_fallback(client):
    # Some seeded talukas (taluka-headquarter towns absent from the village
    # list this master is built from) have no verified Marathi name and
    # fall back to the English spelling -- find one and fix it the same
    # way a dealer would, by "+ Add"-ing the same name with the real
    # Marathi spelling.
    districts = client.get("/api/locations/districts").json()
    all_talukas = []
    for d in districts:
        all_talukas += client.get(f"/api/locations/talukas?district_id={d['id']}").json()
    fallback = next(t for t in all_talukas if t["name_mr"] == t["name_en"])

    resp = client.post(
        "/api/locations/talukas",
        json={"district_id": fallback["district_id"], "name_en": fallback["name_en"], "name_mr": "दुरुस्त नाव"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == fallback["id"]
    assert body["name_mr"] == "दुरुस्त नाव"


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
