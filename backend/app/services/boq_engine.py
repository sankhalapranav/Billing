"""Design totals -> priced BOQ line items (Fixed Cost + PVC Fittings).

Mirrors the reference app's "Fill from calculation" / "Use calculated
counts" pattern: quantities are suggested from the design, every row is
still a normal editable BOQ line afterward. Default component counts below
are conservative, configurable defaults — not hard engineering law — per
Section 33 ("all calculation assumptions should be configurable").
"""
from __future__ import annotations

from dataclasses import dataclass

from app.services.design_engine import DesignResult


@dataclass
class SuggestedBoqLine:
    category_name: str
    section: str  # fixed_cost / pvc_fittings
    quantity: float
    unit: str


def suggest_boq_lines(
    design: DesignResult,
    submain_length_m: float,
    mainline_length_m: float,
    control_valve_count: int,
    flush_valve_count: int,
    filter_count: int = 1,
) -> list[SuggestedBoqLine]:
    takeoffs = design.takeoff_count
    return [
        SuggestedBoqLine("Main Line 1", "fixed_cost", round(mainline_length_m, 1), "m"),
        SuggestedBoqLine("Sub Main Line", "fixed_cost", round(submain_length_m, 1), "m"),
        SuggestedBoqLine("Lateral", "fixed_cost", round(design.total_lateral_length_m, 1), "m"),
        SuggestedBoqLine("Filter", "fixed_cost", filter_count, "No."),
        SuggestedBoqLine("Control Ball Valve", "fixed_cost", control_valve_count, "No."),
        SuggestedBoqLine("Flush Valve", "fixed_cost", flush_valve_count, "No."),
        SuggestedBoqLine("Grommet & Take Off", "pvc_fittings", takeoffs, "No."),
        SuggestedBoqLine("End Cap", "pvc_fittings", takeoffs, "No."),
        SuggestedBoqLine("Joiner", "pvc_fittings", takeoffs, "No."),
    ]
