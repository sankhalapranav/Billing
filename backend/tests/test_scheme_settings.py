"""Scheme Settings' seeded defaults should be generic enough for any
dealer, not the original reference shop's own real details."""


def test_seeded_scheme_settings_have_no_dealer_specific_jurisdiction(client):
    schemes = client.get("/api/schemes").json()
    for scheme in schemes:
        if not scheme["is_built"]:
            continue
        settings = client.get(f"/api/schemes/{scheme['id']}/settings").json()
        # Used to hardcode "Jamner" (the original reference dealer's own
        # town) -- a fresh install for a different dealer has no verified
        # jurisdiction to seed, so this stays blank until set for real.
        assert settings["jurisdiction_town"] is None


def test_seeded_scheme_settings_financial_year_is_current_not_hardcoded(client):
    from app.services.ledger import current_financial_year

    schemes = client.get("/api/schemes").json()
    pocra = next(s for s in schemes if s["code"] == "POCRA")
    settings = client.get(f"/api/schemes/{pocra['id']}/settings").json()
    # Used to hardcode "2026-27" -- would silently go stale for anyone
    # installing this in a later financial year. Compared against a live
    # computation, not another hardcoded literal.
    assert settings["financial_year"] == current_financial_year()
