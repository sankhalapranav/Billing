"""A standalone quotation (created directly, not from a scheme file) can
now declare which scheme it's for -- PoCRA or PMKSY (DBT) -- so the
operator isn't forced to pick whichever scheme happens to be built first.
"""


def test_standalone_quotation_can_declare_its_own_scheme(client):
    farmer = client.post("/api/farmers", json={"name": "Scheme Pick Farmer", "mobile": "9111111111"}).json()
    pmksy = next(s for s in client.get("/api/schemes").json() if s["code"] == "PMKSY")

    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pmksy["id"],
            "date": "2026-09-19",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [{"description": "Filter", "quantity": 1, "unit": "No.", "rate_paise": 405300}],
        },
    ).json()

    assert quote["scheme_id"] == pmksy["id"]
    assert quote["scheme_file_id"] is None

    fetched = client.get(f"/api/quotations/{quote['id']}").json()
    assert fetched["scheme_id"] == pmksy["id"]

    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert printed.status_code == 200
    assert "Pradhan Mantri Krishi Sinchayee Yojana" in printed.text
    assert "Not set" not in printed.text


def test_quotation_with_no_scheme_prints_not_set_not_a_guess(client):
    farmer = client.post("/api/farmers", json={"name": "No Scheme Farmer", "mobile": "9222222222"}).json()
    quote = client.post(
        "/api/quotations",
        json={"farmer_id": farmer["id"], "date": "2026-09-19", "items": []},
    ).json()
    assert quote["scheme_id"] is None
    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "Scheme:</b> Not set" in printed.text
