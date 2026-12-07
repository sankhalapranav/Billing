"""The 12mm/16mm lateral-size business rule: below 2 hectares either size
is allowed; at 2 hectares or above, 16mm is the only option -- a 12mm
pick is silently corrected to 16mm server-side (never just rejected),
matching the frontend's own disabled-option UI. The threshold is based
on the proposed DRIP IRRIGATION area, never the farmer's total land.
"""
from app.services.lateral_rule import enforce_lateral_size


def test_below_threshold_either_size_is_kept():
    assert enforce_lateral_size(1.5, "12mm") == "12mm"
    assert enforce_lateral_size(1.5, "16mm") == "16mm"


def test_at_or_above_threshold_12mm_is_corrected_to_16mm():
    assert enforce_lateral_size(2.0, "12mm") == "16mm"
    assert enforce_lateral_size(5.0, "12mm") == "16mm"


def test_16mm_above_threshold_is_unaffected():
    assert enforce_lateral_size(5.0, "16mm") == "16mm"


def test_no_area_or_no_lateral_size_is_a_no_op():
    assert enforce_lateral_size(None, "12mm") == "12mm"
    assert enforce_lateral_size(5.0, None) is None


def test_quotation_creation_enforces_the_rule(client):
    farmer = client.post("/api/farmers", json={"name": "Lateral Rule Farmer", "mobile": "9111122223"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-12-07",
            "area_ha": 2.5,
            "lateral_size": "12mm",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [],
        },
    ).json()
    assert quote["lateral_size"] == "16mm"


def test_quotation_creation_keeps_12mm_below_threshold(client):
    farmer = client.post("/api/farmers", json={"name": "Lateral Rule Farmer 2", "mobile": "9111122224"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-12-07",
            "area_ha": 1.0,
            "lateral_size": "12mm",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [],
        },
    ).json()
    assert quote["lateral_size"] == "12mm"
