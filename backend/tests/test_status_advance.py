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


def _advance_to_tax_invoice_issued(client, sf):
    # POCRA's own pipeline (status_pipeline.py) puts tax_invoice_issued
    # right after presanction_received -- normally this sets itself the
    # moment a real Tax Invoice is created (quotations.py), but the manual
    # advance endpoint is still the fallback these tests use directly.
    return client.post(f"/api/scheme-files/{sf['id']}/advance/tax_invoice_issued", json={}).json()


def test_cannot_advance_before_presanction(client):
    sf = _build_scheme_file(client)
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    assert resp.status_code == 400


def test_advancing_through_the_full_pipeline(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    assert sf["status"] == "presanction_received"

    sf = _advance_to_tax_invoice_issued(client, sf)
    assert sf["status"] == "tax_invoice_issued"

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


def test_subsidy_claimed_and_received_amounts_are_recorded_separately(client):
    """The actual rupee amount claimed/released, never the quotation's
    own estimate -- and set_installed (no amount field at all) never
    picks up a stray amount_paise from the request."""
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    sf = _advance_to_tax_invoice_issued(client, sf)

    sf = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={"amount_paise": 999900}).json()
    assert sf["subsidy_claimed_amount_paise"] is None
    assert sf["subsidy_received_amount_paise"] is None

    sf = client.post(
        f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={"amount_paise": 5000000}
    ).json()
    assert sf["subsidy_claimed_amount_paise"] == 5000000
    assert sf["subsidy_received_amount_paise"] is None

    sf = client.post(
        f"/api/scheme-files/{sf['id']}/advance/subsidy_received", json={"amount_paise": 4800000}
    ).json()
    assert sf["subsidy_claimed_amount_paise"] == 5000000  # untouched by the later stage
    assert sf["subsidy_received_amount_paise"] == 4800000

    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["subsidy_claimed_amount_paise"] == 5000000
    assert fetched["subsidy_received_amount_paise"] == 4800000


def test_subsidy_amount_is_optional(client):
    """A shop that only wants the date, not the amount, can still click
    the button with no amount_paise at all."""
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    sf = _advance_to_tax_invoice_issued(client, sf)
    client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    sf = client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={}).json()
    assert sf["subsidy_claimed_amount_paise"] is None


def test_cannot_skip_a_stage(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/subsidy_claimed", json={})
    assert resp.status_code == 400
    # Also can't jump straight past tax_invoice_issued to set_installed.
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/set_installed", json={})
    assert resp.status_code == 400


def test_cannot_go_backwards_or_repeat(client):
    sf = _build_scheme_file(client)
    sf = _record_presanction(client, sf)
    sf = _advance_to_tax_invoice_issued(client, sf)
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
