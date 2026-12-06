"""The government's own cost-ceiling table for drip subsidy calculation
(app/services/subsidy_cost_limit.py, app/data/drip_subsidy_cost_limit.csv)
and its effect on Quotation totals: subsidy is calculated on the lower
of the farmer's actual bill and the government's recognised cost for
their lateral spacing/area, per the POCRA circular's own rule.
"""
from app.services.quotation_engine import LineItem, compute_totals
from app.services.subsidy_cost_limit import indicative_cost_paise, known_spacings


def test_known_spacings_cover_all_15_government_categories():
    assert len(known_spacings()) == 15
    # The two spacings the dealer's own BOQ table (pipe_lookup.py) and the
    # quotation UI already support must resolve under their real,
    # zero-padded key -- not the circular's own shorthand ("1.2x0.6").
    assert "1.20x0.60" in known_spacings()
    assert "1.50x0.60" in known_spacings()
    assert "12.00x12.00" in known_spacings()


def test_unknown_spacing_returns_none():
    assert indicative_cost_paise(1.0, "custom") is None
    assert indicative_cost_paise(1.0, None) is None
    assert indicative_cost_paise(None, "1.20x0.60") is None
    # The circular's own shorthand must NOT accidentally match -- only the
    # app's real zero-padded spacing_label format should.
    assert indicative_cost_paise(1.0, "1.2x0.6") is None


def test_exact_breakpoint_matches_table_value():
    # Pocra_File.pdf page 10: 1.20x0.60 spacing at 1 ha = Rs 127501
    assert indicative_cost_paise(1.0, "1.20x0.60") == 127501 * 100


def test_interpolates_between_breakpoints():
    # Halfway between 0.2 ha (Rs 31436) and 0.4 ha (Rs 57241) for 1.20x0.60
    cost = indicative_cost_paise(0.3, "1.20x0.60")
    expected_rupees = (31436 + 57241) / 2
    assert cost == round(expected_rupees * 100)


def test_clamps_outside_published_range():
    low = indicative_cost_paise(0.05, "1.20x0.60")
    high = indicative_cost_paise(10.0, "1.20x0.60")
    assert low == 31436 * 100
    assert high == 619326 * 100


def test_compute_totals_uncapped_when_bill_under_ceiling():
    items = [LineItem(quantity=1, rate_paise=50000)]  # Rs 500 subtotal
    totals = compute_totals(items, cgst_pct=0, sgst_pct=0, subsidy_pct=80, indicative_cost_paise=127501 * 100)
    assert totals.subsidy_capped is False
    assert totals.subsidy_paise == round(50000 * 0.80)


def test_compute_totals_caps_subsidy_when_bill_exceeds_ceiling():
    items = [LineItem(quantity=1, rate_paise=200000 * 100)]  # Rs 2,00,000 subtotal -- way over ceiling
    ceiling_paise = 127501 * 100
    totals = compute_totals(items, cgst_pct=0, sgst_pct=0, subsidy_pct=80, indicative_cost_paise=ceiling_paise)
    assert totals.subsidy_capped is True
    assert totals.subsidy_paise == round(ceiling_paise * 0.80)
    assert totals.subsidy_paise < round(totals.grand_total_paise * 0.80)


def test_compute_totals_without_ceiling_is_unchanged_uncapped_behaviour():
    items = [LineItem(quantity=1, rate_paise=999999 * 100)]
    totals = compute_totals(items, cgst_pct=0, sgst_pct=0, subsidy_pct=80)
    assert totals.subsidy_capped is False
    assert totals.subsidy_paise == round(totals.grand_total_paise * 0.80)


def test_creating_a_real_quotation_applies_the_cap_end_to_end(client):
    farmer = client.post("/api/farmers", json={"name": "Cost Limit Farmer", "mobile": "9600000001"}).json()
    resp = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-05-01",
            "area_ha": 1.0,
            "spacing_label": "1.20x0.60",
            "cgst_pct": 0,
            "sgst_pct": 0,
            "subsidy_pct": 80,
            "items": [{"description": "Way over the govt ceiling", "quantity": 1, "unit": "No.", "rate_paise": 50000000}],
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["indicative_cost_paise"] == 127501 * 100
    assert body["subsidy_capped"] is True
    assert body["subsidy_paise"] == round(127501 * 100 * 0.80)
