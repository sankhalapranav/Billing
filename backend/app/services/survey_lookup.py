"""Optional "fetch field corners from survey/gat number" shortcut,
sitting alongside -- never replacing -- the existing manual map-tapping
flow (FieldMap.tsx). Disabled unless a provider + API key are set under
Settings (app/routers/settings.py); every caller must keep working with
the plain "mark the corners by hand" flow when it's off or a lookup
fails, since this is a desktop app a field agent may be using with no
signal that day.

LegiScore (https://legiscore.in/docs/states/maharashtra/bhunaksha) is
the only provider actually implemented. Its request shapes below are
copied from the shop owner's own supplied documentation; this module
has never been exercised against a live response, because
legiscore.in is not reachable from this build environment (network-
blocked) -- the parsing is a best-effort reading of that documentation,
not something verified end to end. The first real lookup against a
real API key should be treated as this module's actual integration
test: if the response shape doesn't match what's assumed here, this
raises SurveyLookupError with the raw response body included, rather
than crashing opaquely or silently returning wrong coordinates.

MahaBhumi (api.mahabhumi.gov.in), the official government portal, is
deliberately NOT implemented -- the shop owner's own notes on it name
endpoints but not a concrete request/response contract, and guessing
at a government API's exact shape would be worse than admitting the
gap. Selecting it as the provider raises a clear "not supported yet"
error instead of pretending to call it.
"""
from __future__ import annotations

from dataclasses import dataclass

import requests

LEGISCORE_BASE = "https://legiscore.in/api/v1"
REQUEST_TIMEOUT_S = 15


class SurveyLookupError(Exception):
    pass


@dataclass
class SurveyLookupResult:
    corners: list[dict]  # [{"corner": "NW", "latitude": .., "longitude": .., "sequence": 0}, ...]
    area_ha: float | None


def lookup_survey_number(
    provider: str | None,
    api_key: str | None,
    district_name: str,
    taluka_name: str,
    village_name: str,
    survey_no: str,
) -> SurveyLookupResult:
    if not provider or not api_key:
        raise SurveyLookupError(
            "Survey number lookup isn't configured yet -- add an API key under Settings, "
            "or mark the field's corners on the map by hand."
        )
    if provider == "legiscore":
        return _lookup_legiscore(api_key, district_name, taluka_name, village_name, survey_no)
    if provider == "mahabhumi":
        raise SurveyLookupError(
            "MahaBhumi's official API isn't wired up in this build yet -- its exact request/"
            "response format wasn't available when this was built. Use LegiScore instead, or "
            "mark the field's corners on the map by hand."
        )
    raise SurveyLookupError(f"Unknown survey lookup provider '{provider}'.")


def _lookup_code(dim: str, query: str, **extra: str) -> str:
    params = {"state": "maharashtra", "dim": dim, "q": query, **extra}
    try:
        resp = requests.get(f"{LEGISCORE_BASE}/search/lookups", params=params, timeout=REQUEST_TIMEOUT_S)
    except requests.RequestException as e:
        raise SurveyLookupError(f"Could not reach the survey lookup service: {e}") from e
    if resp.status_code != 200:
        raise SurveyLookupError(f"Survey lookup service returned {resp.status_code} for '{query}': {resp.text[:300]}")
    try:
        results = resp.json()
    except ValueError as e:
        raise SurveyLookupError(f"Survey lookup service returned an unreadable response for '{query}'.") from e
    if not results:
        raise SurveyLookupError(f"No match found for '{query}'.")
    first = results[0] if isinstance(results, list) else results
    code = first.get("code") or first.get("id") or first.get("value")
    if not code:
        raise SurveyLookupError(f"Could not read a code out of the lookup response for '{query}': {first!r}")
    return str(code)


def _lookup_legiscore(api_key: str, district_name: str, taluka_name: str, village_name: str, survey_no: str) -> SurveyLookupResult:
    district_code = _lookup_code("mh_bhulekh_district", district_name)
    taluka_code = _lookup_code("mh_bhulekh_taluka", taluka_name, district=district_code)
    village_code = _lookup_code("mh_bhulekh_village", village_name, district=district_code, taluka=taluka_code)

    payload = {
        "state": "maharashtra",
        "search_type": "bhunaksha",
        "params": {
            "district_code": district_code,
            "taluka_code": taluka_code,
            "village_code": village_code,
            "survey_no": survey_no,
        },
    }
    try:
        resp = requests.post(
            f"{LEGISCORE_BASE}/search",
            json=payload,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=REQUEST_TIMEOUT_S,
        )
    except requests.RequestException as e:
        raise SurveyLookupError(f"Could not reach the survey lookup service: {e}") from e
    if resp.status_code != 200:
        raise SurveyLookupError(f"Survey lookup service returned {resp.status_code}: {resp.text[:300]}")
    try:
        data = resp.json()
    except ValueError as e:
        raise SurveyLookupError("Survey lookup service returned an unreadable response.") from e

    points = _extract_points(data)
    if not points:
        raise SurveyLookupError(f"No plot boundary found for survey/gat no. '{survey_no}'.")
    if len(points) != 4:
        raise SurveyLookupError(
            f"This plot has {len(points)} boundary points, not a simple 4-corner rectangle -- "
            "this app only supports 4-corner fields right now. Please mark the corners on the "
            "map by hand instead."
        )

    corners = _points_to_corners(points)
    area_ha = None
    area_value = data.get("area") if isinstance(data, dict) else None
    if isinstance(area_value, (int, float)):
        area_ha = float(area_value)
    return SurveyLookupResult(corners=corners, area_ha=area_ha)


def _extract_points(data: object) -> list[tuple[float, float]]:
    """Best-effort read of a polygon's vertices out of a handful of
    plausible response shapes (a flat list of {lat, lon} objects; a
    GeoJSON-style coordinates ring with [lon, lat] pairs) -- unverified
    against a live response, see this module's own docstring."""
    candidates: list = []
    if isinstance(data, dict):
        for key in ("polygon", "coordinates", "boundary", "vertices", "points"):
            if key in data:
                candidates = data[key]
                break
        geometry = data.get("geometry")
        if not candidates and isinstance(geometry, dict):
            candidates = geometry.get("coordinates")
    elif isinstance(data, list):
        candidates = data

    # A GeoJSON Polygon nests one extra list level (the outer ring).
    while isinstance(candidates, list) and len(candidates) == 1 and isinstance(candidates[0], list) and candidates[0] and isinstance(candidates[0][0], list):
        candidates = candidates[0]

    points: list[tuple[float, float]] = []
    for item in candidates or []:
        if isinstance(item, dict):
            lat = item.get("latitude") or item.get("lat")
            lon = item.get("longitude") or item.get("lon") or item.get("lng")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            # GeoJSON order is [lon, lat]; values are distinguished by
            # magnitude as a defensive fallback, since the lookups above
            # are scoped to Maharashtra (lat ~15-22, lon ~72-80).
            a, b = item[0], item[1]
            lon, lat = (a, b) if abs(a) > abs(b) else (b, a)
        else:
            continue
        if lat is None or lon is None:
            continue
        points.append((float(lat), float(lon)))

    # The source polygon sometimes repeats its first point as its last
    # (closing the ring) -- drop that duplicate before counting corners.
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    return points


def _points_to_corners(points: list[tuple[float, float]]) -> list[dict]:
    """Assigns NW/NE/SE/SW by each point's position relative to the
    quadrilateral's own centroid (not the order the API happened to
    return them in), greedily taking the best match for each compass
    direction in turn so a rotated plot still gets 4 distinct corners --
    independent per-axis max/min can pick the same point twice once the
    rectangle isn't axis-aligned."""
    center_lat = sum(p[0] for p in points) / len(points)
    center_lon = sum(p[1] for p in points) / len(points)
    remaining = list(points)

    def take(lat_sign: float, lon_sign: float) -> tuple[float, float]:
        best = max(remaining, key=lambda p: lat_sign * (p[0] - center_lat) + lon_sign * (p[1] - center_lon))
        remaining.remove(best)
        return best

    nw = take(1, -1)
    ne = take(1, 1)
    se = take(-1, 1)
    sw = take(-1, -1)
    return [
        {"corner": "NW", "latitude": nw[0], "longitude": nw[1], "sequence": 0},
        {"corner": "NE", "latitude": ne[0], "longitude": ne[1], "sequence": 1},
        {"corner": "SE", "latitude": se[0], "longitude": se[1], "sequence": 2},
        {"corner": "SW", "latitude": sw[0], "longitude": sw[1], "sequence": 3},
    ]
