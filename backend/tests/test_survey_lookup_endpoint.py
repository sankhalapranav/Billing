"""GET /api/land-parcels/survey-lookup -- the router wiring around
app/services/survey_lookup.py (unit-tested on its own in
test_survey_lookup.py with mocked HTTP calls)."""
from unittest.mock import MagicMock, patch


def _locations(client):
    districts = client.get("/api/locations/districts").json()
    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    talukas = client.get(f"/api/locations/talukas?district_id={jalgaon['id']}").json()
    jamner = next(t for t in talukas if t["name_en"] == "Jamner")
    villages = client.get(f"/api/locations/villages?taluka_id={jamner['id']}").json()
    village = next(v for v in villages if v["name_en"] == "Kekat Nimbore")
    return jalgaon["id"], jamner["id"], village["id"]


def test_lookup_without_configured_provider_returns_400(client):
    district_id, taluka_id, village_id = _locations(client)
    resp = client.get(
        f"/api/land-parcels/survey-lookup?district_id={district_id}&taluka_id={taluka_id}"
        f"&village_id={village_id}&survey_no=152/2"
    )
    assert resp.status_code == 400
    assert "isn't configured" in resp.json()["detail"]


def test_lookup_with_configured_provider_returns_corners(client):
    district_id, taluka_id, village_id = _locations(client)
    client.put("/api/settings", json={"survey_lookup_provider": "legiscore", "survey_lookup_api_key": "test-key"})

    def mock_resp(json_data, status_code=200):
        r = MagicMock()
        r.status_code = status_code
        r.json.return_value = json_data
        r.text = ""
        return r

    with patch("app.services.survey_lookup.requests.get", return_value=mock_resp([{"code": "27"}])), patch(
        "app.services.survey_lookup.requests.post",
        return_value=mock_resp(
            {
                "polygon": [
                    {"latitude": 20.8102, "longitude": 75.7095},
                    {"latitude": 20.8102, "longitude": 75.7109},
                    {"latitude": 20.8094, "longitude": 75.7109},
                    {"latitude": 20.8094, "longitude": 75.7095},
                ],
                "area": 1.21,
            }
        ),
    ):
        resp = client.get(
            f"/api/land-parcels/survey-lookup?district_id={district_id}&taluka_id={taluka_id}"
            f"&village_id={village_id}&survey_no=152/2"
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["corners"]) == 4
    assert body["area_ha"] == 1.21


def test_lookup_with_unknown_location_ids_returns_404(client):
    client.put("/api/settings", json={"survey_lookup_provider": "legiscore", "survey_lookup_api_key": "test-key"})
    resp = client.get("/api/land-parcels/survey-lookup?district_id=999999&taluka_id=999999&village_id=999999&survey_no=1/1")
    assert resp.status_code == 404
