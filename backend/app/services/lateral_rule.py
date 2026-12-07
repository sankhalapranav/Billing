"""The 12mm/16mm lateral-size business rule: below 2 hectares the farmer
can pick either; at 2 hectares or above, 16mm is the only option (12mm
tubing can't reliably carry the flow a field that size needs). The
threshold is measured against the proposed DRIP IRRIGATION area, not the
farmer's total landholding -- a farmer with 5ha of land but only 1.5ha
going under drip this time still gets the 12mm/16mm choice.
"""
from __future__ import annotations

LARGE_AREA_THRESHOLD_HA = 2.0


def enforce_lateral_size(area_ha: float | None, lateral_size: str | None) -> str | None:
    """Silently corrects an out-of-policy 12mm pick on a >=2ha filing to
    16mm, the same "automatically select, don't just reject" rule the
    frontend's own disabled-option UI implements -- this is the
    server-side backstop so the rule holds even for a direct API call."""
    if area_ha is not None and area_ha >= LARGE_AREA_THRESHOLD_HA and lateral_size == "12mm":
        return "16mm"
    return lateral_size
