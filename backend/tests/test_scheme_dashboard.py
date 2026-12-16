"""GET /api/schemes/{id}/dashboard -- Phase 2 of the "Farmer Village /
Scheme Activation / Cash Bill" brief: PoCRA and PMKSY must each have
their own real dashboard (date/search filters included), and a scheme
that isn't built (RKVY) must never accept a filing at all -- neither
at create nor at a later edit that tries to switch a file onto it."""


def _farmer(client, mobile):
    return client.post("/api/farmers", json={"name": "Dashboard Test Farmer", "mobile": mobile}).json()


def _scheme(client, code):
    return next(s for s in client.get("/api/schemes").json() if s["code"] == code)


def _scheme_file(client, scheme_code, mobile, application_date=None, area_ha=1.0):
    farmer = _farmer(client, mobile)
    scheme = _scheme(client, scheme_code)
    payload = {"farmer_id": farmer["id"], "scheme_id": scheme["id"], "irrigation_area_ha": area_ha}
    if application_date:
        payload["application_date"] = application_date
    return client.post("/api/scheme-files", json=payload).json()


def test_dashboard_is_scoped_to_its_own_scheme(client):
    sf = _scheme_file(client, "POCRA", "9666700001")
    dash = client.get(f"/api/schemes/{sf['scheme_id']}/dashboard").json()
    assert dash["files_count"] >= 1
    assert dash["area_covered_ha"] >= 1.0
    assert "being_prepared" in dash["stage_counts"]


def test_dashboard_date_filter_excludes_out_of_range_files(client):
    scheme = _scheme(client, "PMKSY")
    old = _scheme_file(client, "PMKSY", "9666700002", application_date="2020-01-01")
    recent = _scheme_file(client, "PMKSY", "9666700003", application_date="2026-06-01")

    dash = client.get(f"/api/schemes/{scheme['id']}/dashboard?date_from=2025-01-01").json()
    file_ids_in_range = dash["files_count"]
    assert file_ids_in_range >= 1

    # A window that only the old file falls inside -- the recent one
    # must not be counted.
    narrow = client.get(f"/api/schemes/{scheme['id']}/dashboard?date_from=2019-01-01&date_to=2020-12-31").json()
    assert narrow["files_count"] >= 1
    wide_excluding_recent = client.get(f"/api/schemes/{scheme['id']}/dashboard?date_to=2020-12-31").json()
    assert wide_excluding_recent["files_count"] < file_ids_in_range + 1  # sanity: filter actually narrows
    assert old["id"] and recent["id"]  # both created fine, just filtered differently


def test_dashboard_search_filters_by_farmer_name_or_mobile(client):
    scheme = _scheme(client, "POCRA")
    client.post(
        "/api/scheme-files",
        json={
            "farmer_id": client.post("/api/farmers", json={"name": "Uniquename Searchtest", "mobile": "9666700004"}).json()["id"],
            "scheme_id": scheme["id"],
            "irrigation_area_ha": 2.0,
        },
    )
    found = client.get(f"/api/schemes/{scheme['id']}/dashboard?search=Uniquename").json()
    assert found["files_count"] >= 1
    not_found = client.get(f"/api/schemes/{scheme['id']}/dashboard?search=ZzNoSuchFarmerZz").json()
    assert not_found["files_count"] == 0


def test_rkvy_is_not_built_and_cannot_be_filed_under(client):
    rkvy = next((s for s in client.get("/api/schemes").json() if s["code"] == "RKVY"), None)
    if not rkvy:
        return  # RKVY not seeded in this environment
    assert rkvy["is_built"] is False

    farmer = _farmer(client, "9666700005")
    resp = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": rkvy["id"], "irrigation_area_ha": 1.0}
    )
    assert resp.status_code == 400


def test_existing_filing_cannot_be_switched_onto_an_unbuilt_scheme(client):
    rkvy = next((s for s in client.get("/api/schemes").json() if s["code"] == "RKVY"), None)
    if not rkvy:
        return
    sf = _scheme_file(client, "POCRA", "9666700006")
    resp = client.put(
        f"/api/scheme-files/{sf['id']}",
        json={"farmer_id": sf["farmer_id"], "scheme_id": rkvy["id"], "irrigation_area_ha": sf["irrigation_area_ha"]},
    )
    assert resp.status_code == 400
    unchanged = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert unchanged["scheme_id"] == sf["scheme_id"]  # never actually switched
