"""Plausibility validation for a land parcel's marked boundary corners,
run before any corner save is accepted.

Two distinct outcomes, deliberately not conflated:
- BoundaryValidationError: a hard rejection. The geometry itself cannot
  be accepted (invalid lat/lon, a self-intersecting "bowtie" shape from
  corners marked in the wrong order). Never bypassable by confirmation --
  there is no legitimate real boundary this could be describing.
- BoundaryWarning: a soft flag (implausible size/displacement, a corner
  outside Maharashtra's typical bounds, a likely lat/lon swap). These are
  surfaced to the operator but do not by themselves block a save; only
  the caller's own area-vs-7/12 mismatch check (land_parcels.py) gates on
  requiring explicit confirmation, since a government 7/12 record can
  itself be outdated/wrong -- this module only checks the geometry's own
  internal plausibility, never reconciles it against anything external.

Never used to auto-correct coordinates -- only to accept, warn, or reject.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.services import geometry

# A generous bounding box for Maharashtra -- not a tight fit (real plots
# near a state border could fall slightly outside a tighter one), but
# narrow enough to catch an obviously wrong digit or a swapped lat/lon
# pair, which is the actual failure mode this exists to catch.
MH_LAT_RANGE = (14.5, 22.5)
MH_LON_RANGE = (72.0, 81.5)

# A sanity ceiling, not a real farm-size limit -- existing scheme filings
# in this app run to a few hectares; anything three orders of magnitude
# past that is almost certainly a data-entry error, not a real plot.
MAX_PLAUSIBLE_AREA_HA = 1000.0

# Corners of one real field spanning more than this are almost certainly
# not one plot -- a misplaced corner or a decimal-point typo.
MAX_PLAUSIBLE_SPAN_M = 5000.0


class BoundaryValidationError(Exception):
    pass


@dataclass
class BoundaryWarning:
    code: str
    message: str


@dataclass
class BoundaryCheckResult:
    warnings: list[BoundaryWarning] = field(default_factory=list)
    area_ha: float | None = None


def _looks_swapped(lat: float, lon: float) -> bool:
    """True when latitude falls in the plausible LONGITUDE range and
    longitude falls in the plausible LATITUDE range -- the signature of
    an operator entering the two values into the wrong fields."""
    lat_in_lon_range = MH_LON_RANGE[0] <= lat <= MH_LON_RANGE[1]
    lon_in_lat_range = MH_LAT_RANGE[0] <= lon <= MH_LAT_RANGE[1]
    return lat_in_lon_range and lon_in_lat_range


def validate_boundary_corners(corners: list[dict]) -> BoundaryCheckResult:
    result = BoundaryCheckResult()
    if len(corners) < 3:
        return result

    for c in corners:
        lat, lon = c["latitude"], c["longitude"]
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            raise BoundaryValidationError(
                f"Corner ({lat}, {lon}) is not a valid latitude/longitude -- latitude must be "
                "between -90 and 90, longitude between -180 and 180."
            )
        if _looks_swapped(lat, lon):
            result.warnings.append(
                BoundaryWarning(
                    "possible_coordinate_swap",
                    f"Corner ({lat:.5f}, {lon:.5f}) looks like latitude and longitude may be "
                    "swapped -- this app's farms are in Maharashtra, where latitude is roughly "
                    "15-22 and longitude roughly 73-81.",
                )
            )
        elif not (MH_LAT_RANGE[0] <= lat <= MH_LAT_RANGE[1]) or not (MH_LON_RANGE[0] <= lon <= MH_LON_RANGE[1]):
            result.warnings.append(
                BoundaryWarning(
                    "outside_maharashtra",
                    f"Corner ({lat:.5f}, {lon:.5f}) falls outside Maharashtra's typical bounds -- "
                    "double-check this pin.",
                )
            )

    field_proj = geometry.project_corners(corners)
    if field_proj.polygon is None:
        return result

    if not field_proj.polygon.is_valid:
        raise BoundaryValidationError(
            'These corners form a self-intersecting shape (a "bowtie") -- the corners are '
            "likely marked in the wrong order (e.g. NW/NE/SE/SW swapped). Re-mark them in order "
            "around the field's actual edge."
        )

    area_ha = field_proj.polygon.area / 10_000
    result.area_ha = area_ha
    if area_ha > MAX_PLAUSIBLE_AREA_HA:
        result.warnings.append(
            BoundaryWarning(
                "implausibly_large",
                f"This boundary works out to {area_ha:.1f} ha -- implausibly large for a single "
                "farm plot. Check for a misplaced corner or a decimal-point typo.",
            )
        )

    xs = [p[0] for p in field_proj.points_m]
    ys = [p[1] for p in field_proj.points_m]
    span_m = max(max(xs) - min(xs), max(ys) - min(ys))
    if span_m > MAX_PLAUSIBLE_SPAN_M:
        result.warnings.append(
            BoundaryWarning(
                "implausibly_displaced",
                f"These corners span {span_m / 1000:.1f} km -- one of them may be far from the "
                "others (a typo in a digit, or a corner marked on the wrong part of the map).",
            )
        )

    return result
