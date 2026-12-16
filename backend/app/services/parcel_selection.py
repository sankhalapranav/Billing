"""Partial-area selection within a land parcel's original boundary.

Validates and computes area for a DesignSelectionPolygon against its
parent LandParcel's own boundary, reusing the same real Shapely/pyproj
projection app.services.geometry already provides elsewhere in this app
-- area and containment are always computed from the actual submitted
geometry, never a typed/subtracted scalar. See
LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md.
"""
from __future__ import annotations

from dataclasses import dataclass

from shapely.geometry import Polygon

from app.services import geometry

# Containment/overlap checks tolerate this many square metres of
# floating-point/projection noise (e.g. a selection's own corner landing a
# hair outside the parcel's edge due to independent rounding) rather than
# rejecting a selection a human would clearly call "inside" or "distinct."
_AREA_TOLERANCE_M2 = 0.01


class SelectionValidationError(Exception):
    pass


@dataclass
class SelectionGeometryResult:
    selected_area_ha: float
    original_area_ha: float


def _project_together(parcel_corners: list[dict], selection_corners: list[dict]) -> tuple[Polygon, Polygon]:
    """Projects the parcel's and the candidate selection's corners into ONE
    consistent local metric frame (one UTM zone, chosen from their combined
    centroid) so containment/overlap checks never compare two polygons that
    were each independently -- and therefore slightly differently --
    projected."""
    combined = parcel_corners + selection_corners
    field = geometry.project_corners(combined)
    n = len(parcel_corners)
    parcel_poly = Polygon(field.points_m[:n])
    selection_poly = Polygon(field.points_m[n:])
    return parcel_poly, selection_poly


def validate_and_measure(
    parcel_corners: list[dict],
    selection_corners: list[dict],
    other_selection_corner_sets: list[list[dict]],
    allow_overlap: bool,
) -> SelectionGeometryResult:
    if len(parcel_corners) < 3:
        raise SelectionValidationError("The original parcel has no boundary to select within yet.")
    if len(selection_corners) < 3:
        raise SelectionValidationError("A selection needs at least 3 points to form a polygon.")

    parcel_poly, selection_poly = _project_together(parcel_corners, selection_corners)

    if not parcel_poly.is_valid:
        raise SelectionValidationError("The original parcel boundary is not a valid polygon.")
    if not selection_poly.is_valid or selection_poly.is_empty:
        raise SelectionValidationError("The selected area is self-intersecting or invalid.")

    outside_area = selection_poly.difference(parcel_poly).area
    if outside_area > _AREA_TOLERANCE_M2:
        raise SelectionValidationError(
            "The selected area must be fully inside the original parcel boundary "
            f"(approximately {outside_area:.1f} m² of it falls outside)."
        )

    if not allow_overlap:
        for other_corners in other_selection_corner_sets:
            if len(other_corners) < 3:
                continue
            _, other_poly = _project_together(parcel_corners, other_corners)
            overlap_area = selection_poly.intersection(other_poly).area
            if overlap_area > _AREA_TOLERANCE_M2:
                raise SelectionValidationError(
                    "This selection overlaps another existing selection on the same parcel "
                    f"(approximately {overlap_area:.1f} m²). Enable 'allow overlap' explicitly "
                    "if this is intentional."
                )

    return SelectionGeometryResult(
        selected_area_ha=round(selection_poly.area / 10_000, 4),
        original_area_ha=round(parcel_poly.area / 10_000, 4),
    )


def remaining_area_ha(parcel_corners: list[dict], all_selection_corner_sets: list[list[dict]]) -> float:
    """Original parcel area minus the union of every given selection's
    area -- always recomputed from real geometry, never a running
    subtraction of possibly-stale stored numbers."""
    if len(parcel_corners) < 3:
        return 0.0

    combined_corners = list(parcel_corners)
    spans: list[tuple[int, int]] = []
    for s in all_selection_corner_sets:
        start = len(combined_corners)
        combined_corners += s
        spans.append((start, start + len(s)))

    field = geometry.project_corners(combined_corners)
    parcel_poly = Polygon(field.points_m[: len(parcel_corners)])

    union: Polygon | None = None
    for start, end in spans:
        if end - start < 3:
            continue
        poly = Polygon(field.points_m[start:end])
        union = poly if union is None else union.union(poly)

    remaining = parcel_poly.difference(union) if union is not None else parcel_poly
    return round(remaining.area / 10_000, 4)
