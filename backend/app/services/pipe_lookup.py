"""Area-based pipe/lateral/valve lookup.

This is the dealer's own reference table (`app/data/drip_pipe_lookup.csv`,
digitized from their `drip_calculation.pdf` and verified cell-by-cell
against it) for quickly sizing a mainline/submain and lateral run straight
from a field's area in hectares, independent of the field's actual shape.
It is a *different, complementary* calculation path from
`design_engine.py`'s polygon-based lateral generation: this one needs
nothing but Area (ha) and a lateral-spacing choice, matching how the shop
already estimates jobs in Excel before (or instead of) drawing the field
on the map.

The table runs from 0.20 to 5.00 ha in 0.01 ha steps. A requested area is
rounded to the nearest 0.01 ha and clamped into that range -- this mirrors
an approximate-match VLOOKUP, which is how the source sheet is used.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "drip_pipe_lookup.csv"

LATERAL_SPACING_COLUMNS = {
    "1.50x0.60": "lat_150x060",
    "1.20x0.60": "lat_120x060",
}


@dataclass
class ValveSpec:
    count: int
    size_mm: str


@dataclass
class PipeLookupResult:
    area_ha: float  # the matched table row, not necessarily the input
    pipe_lengths_m: dict[str, float]  # {"50mm": .., "63mm": .., "75mm": .., "90mm": ..}
    lateral_length_m: float
    lateral_spacing_label: str
    control_valves: list[ValveSpec]
    flush_valve: ValveSpec | None


def _parse_valve(cell: str) -> ValveSpec | None:
    cell = cell.strip()
    if cell in ("", "0"):
        return None
    m = re.match(r"(\d+)-(\d+)mm", cell)
    if not m:
        return None
    return ValveSpec(count=int(m.group(1)), size_mm=f"{m.group(2)}mm")


_TABLE: list[dict] | None = None


def _load_table() -> list[dict]:
    global _TABLE
    if _TABLE is None:
        with CSV_PATH.open() as f:
            _TABLE = list(csv.DictReader(f))
    return _TABLE


def lookup(area_ha: float, lateral_spacing: str) -> PipeLookupResult:
    """lateral_spacing: one of LATERAL_SPACING_COLUMNS' keys, e.g. '1.20x0.60'."""
    table = _load_table()
    if lateral_spacing not in LATERAL_SPACING_COLUMNS:
        raise ValueError(f"Unknown lateral spacing '{lateral_spacing}'; expected one of {list(LATERAL_SPACING_COLUMNS)}")
    lat_col = LATERAL_SPACING_COLUMNS[lateral_spacing]

    min_area = float(table[0]["area_ha"])
    max_area = float(table[-1]["area_ha"])
    clamped = min(max(area_ha, min_area), max_area)
    target = round(round(clamped / 0.01) * 0.01, 2)

    row = min(table, key=lambda r: abs(float(r["area_ha"]) - target))

    pipe_lengths = {
        "50mm": float(row["p50mm"]),
        "63mm": float(row["p63mm"]),
        "75mm": float(row["p75mm"]),
        "90mm": float(row["p90mm"]),
    }
    control_valves = [v for v in (_parse_valve(row["cv1"]), _parse_valve(row["cv2"]), _parse_valve(row["cv3"])) if v]
    flush = _parse_valve(row["flash_valve"])

    return PipeLookupResult(
        area_ha=float(row["area_ha"]),
        pipe_lengths_m=pipe_lengths,
        lateral_length_m=float(row[lat_col]),
        lateral_spacing_label=lateral_spacing,
        control_valves=control_valves,
        flush_valve=flush,
    )
