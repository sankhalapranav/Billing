"""Survey number -> field corners lookup (app/services/survey_lookup.py),
an optional shortcut that sits alongside the existing manual map-tapping
flow, never replacing it. legiscore.in is unreachable from this build
environment, so every HTTP call is mocked here against the response
shapes described in the shop owner's own supplied documentation --
this is not a substitute for a real, live test against an actual key.
"""
from unittest.mock import MagicMock, patch

import pytest

from app.services.survey_lookup import SurveyLookupError, lookup_survey_number


def test_no_provider_configured_raises_clear_error():
    with pytest.raises(SurveyLookupError, match="isn't configured"):
        lookup_survey_number(None, None, "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")


def test_unknown_provider_raises():
    with pytest.raises(SurveyLookupError, match="Unknown survey lookup provider"):
        lookup_survey_number("bogus", "key123", "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")


def test_mahabhumi_provider_raises_not_supported():
    with pytest.raises(SurveyLookupError, match="MahaBhumi"):
        lookup_survey_number("mahabhumi", "key123", "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")


def _mock_response(status_code=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.text = text
    return resp


def test_legiscore_happy_path_with_flat_lat_lon_objects():
    lookup_responses = [
        _mock_response(json_data=[{"code": "27"}]),  # district
        _mock_response(json_data=[{"code": "03"}]),  # taluka
        _mock_response(json_data=[{"code": "553421"}]),  # village
    ]
    search_response = _mock_response(
        json_data={
            "polygon": [
                {"latitude": 20.8102, "longitude": 75.7095},
                {"latitude": 20.8102, "longitude": 75.7109},
                {"latitude": 20.8094, "longitude": 75.7109},
                {"latitude": 20.8094, "longitude": 75.7095},
            ],
            "area": 1.21,
        }
    )
    with patch("app.services.survey_lookup.requests.get", side_effect=lookup_responses) as mock_get, patch(
        "app.services.survey_lookup.requests.post", return_value=search_response
    ) as mock_post:
        result = lookup_survey_number("legiscore", "test-key", "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")

    assert mock_get.call_count == 3
    assert mock_post.call_count == 1
    assert result.area_ha == 1.21
    assert len(result.corners) == 4
    by_corner = {c["corner"]: c for c in result.corners}
    assert by_corner["NW"]["latitude"] == pytest.approx(20.8102)
    assert by_corner["NW"]["longitude"] == pytest.approx(75.7095)
    assert by_corner["SE"]["latitude"] == pytest.approx(20.8094)
    assert by_corner["SE"]["longitude"] == pytest.approx(75.7109)


def test_legiscore_geojson_style_coordinates():
    lookup_responses = [_mock_response(json_data=[{"code": "27"}])] * 3
    search_response = _mock_response(
        json_data={
            "geometry": {
                "coordinates": [
                    [
                        [75.7095, 20.8102],
                        [75.7109, 20.8102],
                        [75.7109, 20.8094],
                        [75.7095, 20.8094],
                        [75.7095, 20.8102],  # closing the ring
                    ]
                ]
            }
        }
    )
    with patch("app.services.survey_lookup.requests.get", side_effect=lookup_responses), patch(
        "app.services.survey_lookup.requests.post", return_value=search_response
    ):
        result = lookup_survey_number("legiscore", "test-key", "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")
    assert len(result.corners) == 4


def test_legiscore_non_rectangular_plot_is_rejected_not_approximated():
    lookup_responses = [_mock_response(json_data=[{"code": "27"}])] * 3
    search_response = _mock_response(
        json_data={
            "polygon": [
                {"latitude": 20.8102, "longitude": 75.7095},
                {"latitude": 20.8102, "longitude": 75.7109},
                {"latitude": 20.8098, "longitude": 75.7112},
                {"latitude": 20.8094, "longitude": 75.7109},
                {"latitude": 20.8094, "longitude": 75.7095},
            ]
        }
    )
    with patch("app.services.survey_lookup.requests.get", side_effect=lookup_responses), patch(
        "app.services.survey_lookup.requests.post", return_value=search_response
    ):
        with pytest.raises(SurveyLookupError, match="5 boundary points"):
            lookup_survey_number("legiscore", "test-key", "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")


def test_legiscore_district_not_found_raises():
    with patch("app.services.survey_lookup.requests.get", return_value=_mock_response(json_data=[])):
        with pytest.raises(SurveyLookupError, match="No match found"):
            lookup_survey_number("legiscore", "test-key", "Nowhere District", "X", "Y", "1/1")


def test_legiscore_http_error_surfaces_status_and_body():
    with patch("app.services.survey_lookup.requests.get", return_value=_mock_response(status_code=401, text="Invalid API key")):
        with pytest.raises(SurveyLookupError, match="401"):
            lookup_survey_number("legiscore", "bad-key", "Jalgaon", "Jamner", "Kekat Nimbore", "152/2")
