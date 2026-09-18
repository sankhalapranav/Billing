"""The fixed nine micro-irrigation component categories tracked by
Annexure 5(A) (Purchase Register) and Annexure D (Sales Register), copied
verbatim -- codes, BIS standard numbers and grouping -- from the real
government Parishisht 5(अ)/ड forms and the reference "DRIP" application's
own Purchase/Sales/Stock Book screens. These are fixed regulatory
categories, not derived from this shop's own product catalog, so they
never change shop to shop.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BisCategory:
    code: str
    label: str
    bis_note: str | None
    unit: str
    group: str  # "drip" or "sprinkler"


BIS_CATEGORIES: list[BisCategory] = [
    BisCategory("pvc_pipe", "PVC pipe", None, "m", "drip"),
    BisCategory("lateral", "Lateral", "BIS 12786, metre", "m", "drip"),
    BisCategory("emitter_online", "Emitter (online)", "BIS 13487", "No.", "drip"),
    BisCategory("emitter_inline", "Emitter (inline)", "BIS 13488", "No.", "drip"),
    BisCategory("filter", "Filter", "BIS 12785", "No.", "drip"),
    BisCategory("dripper", "Dripper", None, "No.", "drip"),
    BisCategory("sprinkler_pipe_1", "Sprinkler pipe (polyethylene)", "BIS 14151 Part-I", "No.", "sprinkler"),
    BisCategory("sprinkler_pipe_2", "Sprinkler pipe (QCPP)", "BIS 14151 Part-II", "No.", "sprinkler"),
    BisCategory("rotating_nozzle", "Rotating sprinkler nozzle", "BIS 12232", "No.", "sprinkler"),
]

BIS_CATEGORY_CODES: list[str] = [c.code for c in BIS_CATEGORIES]

# Stock Book collapses the three sprinkler columns into one, matching the
# reference app's own Stock Book table (unlike Purchase/Sales, which keep
# them separate).
SPRINKLER_CODES = [c.code for c in BIS_CATEGORIES if c.group == "sprinkler"]
STOCK_BOOK_CATEGORIES: list[BisCategory] = [c for c in BIS_CATEGORIES if c.group == "drip"] + [
    BisCategory("sprinkler_set", "Sprinkler set", None, "No.", "sprinkler")
]
