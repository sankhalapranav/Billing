"""Adding a subsidy rate revision (POST /schemes/{id}/subsidy-rates) is
generic across any scheme -- the endpoint already existed, but with no
request validation and no UI to call it for anything but the hardcoded
PoCRA case. This locks in the validated, scheme-agnostic behavior: the
newest rate becomes the active one and older ones are retired, never
edited, so a file claimed under an old revision keeps its own numbers.
"""


def _pmksy_id(client):
    return next(s for s in client.get("/api/schemes").json() if s["code"] == "PMKSY")["id"]


def test_adding_a_subsidy_rate_makes_it_the_active_one(client):
    scheme_id = _pmksy_id(client)
    first = client.post(
        f"/api/schemes/{scheme_id}/subsidy-rates",
        json={
            "revision_label": "2026-01",
            "sc_st_pct": 90,
            "small_farmer_pct": 80,
            "other_pct": 75,
            "small_farmer_threshold_ha": 2.0,
            "effective_from": "2026-01-01",
        },
    ).json()
    assert first["is_active"] is True

    second = client.post(
        f"/api/schemes/{scheme_id}/subsidy-rates",
        json={
            "revision_label": "2026-06",
            "sc_st_pct": 90,
            "small_farmer_pct": 82,
            "other_pct": 77,
            "small_farmer_threshold_ha": 2.0,
            "effective_from": "2026-06-01",
        },
    ).json()
    assert second["is_active"] is True

    rates = client.get(f"/api/schemes/{scheme_id}/subsidy-rates").json()
    first_now = next(r for r in rates if r["id"] == first["id"])
    assert first_now["is_active"] is False  # rates are added, never edited -- but retired when superseded


def test_subsidy_rate_for_unknown_scheme_is_rejected(client):
    resp = client.post(
        "/api/schemes/999999/subsidy-rates",
        json={
            "revision_label": "x",
            "sc_st_pct": 90,
            "small_farmer_pct": 80,
            "other_pct": 75,
            "effective_from": "2026-01-01",
        },
    )
    assert resp.status_code == 404


def test_subsidy_rate_missing_required_field_is_rejected(client):
    scheme_id = _pmksy_id(client)
    resp = client.post(f"/api/schemes/{scheme_id}/subsidy-rates", json={"revision_label": "incomplete"})
    assert resp.status_code == 422
