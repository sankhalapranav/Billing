"""Pre-sanction (पूर्वसंमती) tracking: the real government approval that has
to arrive before installation/billing can proceed, valid for 30 days from
the date it's granted. Recording it saves the letter against the specific
scheme file (a farmer can have more than one filing over the years),
moves the file into the "presanction_received" pipeline stage (already a
recognised status in app/routers/schemes.py::STATUS_STAGES, but nothing
set it before this endpoint), and the remaining-validity countdown is
always computed live from presanction_date -- never stored, so it can
never go stale.
"""
import io
from datetime import date, timedelta


def _build_scheme_file(client):
    farmer = client.post("/api/farmers", json={"name": "Presanction Test Farmer", "mobile": "9444444444"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    return client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0},
    ).json()


def test_presanction_has_no_countdown_until_recorded(client):
    sf = _build_scheme_file(client)
    assert sf["status"] == "being_prepared"
    assert sf["presanction_date"] is None
    assert sf["presanction_valid_until"] is None
    assert sf["presanction_days_remaining"] is None


def test_recording_presanction_sets_status_and_countdown(client):
    sf = _build_scheme_file(client)
    today = date.today().isoformat()

    resp = client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00042", "presanction_date": today},
    )
    assert resp.status_code == 200
    updated = resp.json()

    assert updated["status"] == "presanction_received"
    assert updated["presanction_number"] == "PS/2026/00042"
    assert updated["presanction_date"] == today
    assert updated["presanction_valid_until"] == (date.today() + timedelta(days=30)).isoformat()
    assert updated["presanction_days_remaining"] == 30

    # A fresh GET recomputes the same countdown, not a stored snapshot.
    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["presanction_days_remaining"] == 30


def test_presanction_days_remaining_goes_negative_after_expiry(client):
    sf = _build_scheme_file(client)
    expired_date = (date.today() - timedelta(days=40)).isoformat()

    resp = client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00099", "presanction_date": expired_date},
    )
    updated = resp.json()
    assert updated["presanction_days_remaining"] == -10  # 40 days elapsed - 30 day validity


def test_recording_presanction_tracks_which_user_did_it(client):
    """Real per-user accountability: whichever signed-in account actually
    called this endpoint gets attributed, not left as a shared/anonymous
    action."""
    sf = _build_scheme_file(client)
    today = date.today().isoformat()

    resp = client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00777", "presanction_date": today},
    )
    updated = resp.json()

    me = client.get("/api/auth/me").json()
    assert updated["presanction_recorded_by_user_id"] == me["id"]
    assert updated["presanction_recorded_by"]["id"] == me["id"]
    assert updated["presanction_recorded_by"]["name"] == me["name"]

    # A fresh GET carries the same attribution -- it's a stored fact, not
    # something only returned by the recording call itself.
    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["presanction_recorded_by_user_id"] == me["id"]


def test_presanction_letter_upload_saves_against_this_scheme_file(client):
    sf = _build_scheme_file(client)
    today = date.today().isoformat()

    resp = client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00123", "presanction_date": today},
        files={"file": ("presanction.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
    )
    assert resp.status_code == 200

    docs = client.get(f"/api/farmers/{sf['farmer_id']}/documents?scheme_file_id={sf['id']}").json()
    assert len(docs) == 1
    assert docs[0]["doc_type"] == "presanction_letter"
    assert docs[0]["scheme_file_id"] == sf["id"]

    # A document uploaded for a *different* filing by the same farmer
    # doesn't show up here -- multiple filings over the years stay separate.
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    other_sf = client.post(
        "/api/scheme-files", json={"farmer_id": sf["farmer_id"], "scheme_id": pocra["id"]}
    ).json()
    other_docs = client.get(f"/api/farmers/{sf['farmer_id']}/documents?scheme_file_id={other_sf['id']}").json()
    assert other_docs == []
