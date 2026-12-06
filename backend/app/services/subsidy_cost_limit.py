"""Government "Indicative Cost" ceiling for drip-irrigation subsidy
calculation (`app/data/drip_subsidy_cost_limit.csv`, transcribed from the
POCRA project's own circular forwarding the national PMKSY "Per Drop
More Crop" cost-limit table -- Pocra_File.pdf, page 10, section 9A).

The circular's own rule (section 8.D): if a farmer's actual bill is
higher than the government's recognised cost for their lateral spacing
and area, the subsidy is calculated on the *lower* of the two -- never
on the farmer's full bill. This module is that cap, looked up by
spacing label and interpolated for an area between the table's seven
published breakpoints (0.2/0.4/1/2/3/4/5 ha); outside that range the
nearest endpoint is used, the same clamping convention already used by
`pipe_lookup.py` for its own (differently-shaped) area table.

CAUTION: this table was transcribed from a scanned government circular
by AI vision, not from a live/machine-readable government source
(government domains are network-blocked in this build environment).
Spot-check it cell-by-cell against the original PDF before trusting it
for a real farmer's subsidy -- see the PMKSY scheme's own
`authority_note` (app/seed.py) for the same caution.
"""
from __future__ import annotations

import csv
from pathlib import Path

# Spacing labels use the same zero-padded "{row}x{plant}" format as
# Quotation.spacing_label / pipe_lookup.py's LATERAL_SPACING_COLUMNS
# (e.g. "1.20x0.60", "1.50x0.60") -- not the loose "1.2x0.6" the source
# circular itself shortens to, so the two already-supported spacings
# resolve to a real ceiling instead of silently missing the table.
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "drip_subsidy_cost_limit.csv"

AREA_BREAKPOINTS_HA = [0.2, 0.4, 1.0, 2.0, 3.0, 4.0, 5.0]
_AREA_COLUMNS = ["area_0.2", "area_0.4", "area_1", "area_2", "area_3", "area_4", "area_5"]

_TABLE: dict[str, list[float]] | None = None


def _load_table() -> dict[str, list[float]]:
    global _TABLE
    if _TABLE is None:
        table: dict[str, list[float]] = {}
        with CSV_PATH.open() as f:
            for row in csv.DictReader(f):
                table[row["spacing_label"]] = [float(row[col]) for col in _AREA_COLUMNS]
        _TABLE = table
    return _TABLE


def known_spacings() -> list[str]:
    return list(_load_table().keys())


def indicative_cost_paise(area_ha: float | None, spacing_label: str | None) -> int | None:
    """Returns None (meaning: no cap applies) when the area is missing or
    the spacing isn't one of this table's 15 government-recognised
    drip categories -- callers should leave the subsidy uncapped in
    that case, exactly as before this table existed."""
    if area_ha is None or not spacing_label:
        return None
    table = _load_table()
    costs_rupees = table.get(spacing_label)
    if costs_rupees is None:
        return None

    clamped = min(max(area_ha, AREA_BREAKPOINTS_HA[0]), AREA_BREAKPOINTS_HA[-1])
    for i in range(len(AREA_BREAKPOINTS_HA) - 1):
        lo_area, hi_area = AREA_BREAKPOINTS_HA[i], AREA_BREAKPOINTS_HA[i + 1]
        if lo_area <= clamped <= hi_area:
            lo_cost, hi_cost = costs_rupees[i], costs_rupees[i + 1]
            if hi_area == lo_area:
                cost_rupees = lo_cost
            else:
                fraction = (clamped - lo_area) / (hi_area - lo_area)
                cost_rupees = lo_cost + fraction * (hi_cost - lo_cost)
            return round(cost_rupees * 100)
    return None
