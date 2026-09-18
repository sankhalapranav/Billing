"""GET /scheme-files/{id}/checklist ("Still to Complete") returns
translation *keys*, not English display text -- the frontend looks each
one up via `t("checklist." + key)` (en.json/mr.json) so the list reads
correctly in whichever language is selected. This used to send raw
English strings straight from the backend, which could never be
translated no matter how complete the frontend's own i18n pass got.
"""


def _build_scheme_file(client):
    farmer = client.post("/api/farmers", json={"name": "Checklist Test Farmer", "mobile": "9555555555"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    return client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": pocra["id"]},
    ).json()


def test_checklist_lists_every_missing_key_for_a_blank_filing(client):
    sf = _build_scheme_file(client)
    resp = client.get(f"/api/scheme-files/{sf['id']}/checklist")
    assert resp.status_code == 200
    items = resp.json()["items"]

    assert set(items) == {
        "farmer_identity_number",
        "pump_capacity",
        "manufacturing_company",
        "field_corners",
    }
    # Never raw English -- every item is a short translation-key token.
    for item in items:
        assert " " not in item
        assert item == item.lower()


def test_checklist_drops_items_as_fields_get_filled(client):
    sf = _build_scheme_file(client)

    client.put(f"/api/farmers/{sf['farmer_id']}", json={"name": "Checklist Test Farmer", "farmer_identity_number": "12345678901"})
    client.put(f"/api/scheme-files/{sf['id']}", json={"farmer_id": sf["farmer_id"], "scheme_id": sf["scheme_id"], "pump_capacity_hp": 5.0})

    items = client.get(f"/api/scheme-files/{sf['id']}/checklist").json()["items"]
    assert "farmer_identity_number" not in items
    assert "pump_capacity" not in items
    assert "manufacturing_company" in items
    assert "field_corners" in items


def test_checklist_is_empty_once_everything_is_filled(client):
    from tests.test_papers import _build_test_file

    sf = _build_test_file(client)
    items = client.get(f"/api/scheme-files/{sf['id']}/checklist").json()["items"]
    assert items == []
