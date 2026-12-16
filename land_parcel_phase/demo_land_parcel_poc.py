"""Proof-of-concept demonstration for the land-parcel fetch + partial-area
selection phase (see LAND_PARCEL_FEASIBILITY_AND_API_REPORT.md,
LAND_PARCEL_DEMO_REPORT.md, LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md).

This file is NEW and ADDITIVE ONLY: it is not imported by, or wired into,
any existing route, model, or app startup path, so it does not modify the
frozen v1.1.0 release. It uses only synthetic, clearly-labeled sample
geometry -- no real government data was fetched, and no coordinates for
any real gat/survey number are claimed or invented here.

It reuses the existing, already-validated projection logic from
app.services.geometry (Shapely + pyproj, the same real UTM projection the
live app already uses for farmer land parcels) rather than duplicating it,
per the "reuse existing validated functions" instruction.

Run from the repo root:
    cd backend && python ../land_parcel_phase/demo_land_parcel_poc.py
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from shapely.geometry import Polygon  # noqa: E402

from app.services import geometry  # noqa: E402 -- the app's own real projection code


@dataclass
class ParcelFetchResult:
    source: str
    verification_status: str
    district: str
    taluka: str
    village: str
    gat_no: str
    hissa_no: str | None
    recorded_area_ha: float | None
    corners: list[dict]
    retrieved_at: str


class LandParcelProvider:
    """Module 9's provider abstraction: authorised sources can be added or
    replaced without rewriting the application. Every concrete provider
    must honestly report its own `source` and `verification_status` --
    none may claim "official_cadastral" unless it genuinely queried one."""

    def fetch(self, district: str, taluka: str, village: str, gat_no: str,
              hissa_no: str | None = None) -> ParcelFetchResult:
        raise NotImplementedError


class SyntheticDemoProvider(LandParcelProvider):
    """The ONLY provider implemented in this phase. No real government
    system is contacted. Returns a fixed, deliberately-synthetic ~1 ha
    rectangle so the rest of the pipeline (projection, partial selection,
    remaining-area math) can be demonstrated end-to-end without touching
    any real land record."""

    def fetch(self, district, taluka, village, gat_no, hissa_no=None):
        base_lat, base_lon = 19.000000, 75.000000  # synthetic origin, not a real surveyed point
        dlat = 100 / 111_320  # ~100 m north-south in degrees at this latitude
        dlon = 100 / (111_320 * 0.9455)  # ~100 m east-west, approx cos(19 deg)
        corners = [
            {"latitude": base_lat, "longitude": base_lon},
            {"latitude": base_lat, "longitude": base_lon + dlon},
            {"latitude": base_lat + dlat, "longitude": base_lon + dlon},
            {"latitude": base_lat + dlat, "longitude": base_lon},
        ]
        return ParcelFetchResult(
            source="synthetic_demo",
            verification_status="unverified_demo_data",
            district=district, taluka=taluka, village=village,
            gat_no=gat_no, hissa_no=hissa_no,
            recorded_area_ha=1.00,
            corners=corners,
            retrieved_at="DEMO-RUN (not a real retrieval timestamp)",
        )


def demo_module1_2_fetch():
    print("=== Module 1/2 demo: synthetic parcel fetch ===")
    provider = SyntheticDemoProvider()
    result = provider.fetch("Jalgaon", "Jamner", "Pimpalkhed", "40", None)
    field = geometry.project_corners(result.corners)  # real app code, not reimplemented
    computed_area_ha = geometry.field_area_ha(field)
    print(f"source={result.source} verification_status={result.verification_status}")
    print(f"district={result.district} taluka={result.taluka} village={result.village} "
          f"gat_no={result.gat_no}")
    print(f"recorded_area_ha (as the mock source reports it)={result.recorded_area_ha}")
    print(f"computed_area_ha (from actual projected geometry)={computed_area_ha}")
    print("Note: a small difference between recorded and computed area is expected and "
          "correct -- this is exactly why §Module4 requires computing from real geometry, "
          "never substituting the recorded scalar.")
    return field


def demo_module4_partial_selection():
    print("\n=== Module 4 demo: partial-area selection + remaining area ===")
    # From this point on, the pipeline works in the projected metric frame,
    # exactly like the live app's own Design/DesignLine tables already do
    # (geometry_json is stored in meters, not raw lat/lon degrees) -- so
    # this demo builds a clean 100m x 100m metric square directly, rather
    # than re-using Module 1/2's lat/lon round-trip (which, realistically,
    # is never a perfect square in projected meters -- see the ~0.994 vs
    # 1.00 ha note above -- and isn't the representative shape for this
    # module's own job).
    original_polygon = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])
    # A 90m x 90m sub-square anchored at one corner -- contained by
    # construction, demonstrating the ~0.81 ha example from the brief.
    design_polygon = Polygon([(0, 0), (90, 0), (90, 90), (0, 90)])
    assert original_polygon.contains(design_polygon), "selection must be inside original parcel"
    assert design_polygon.is_valid and not design_polygon.is_empty
    assert design_polygon.area <= original_polygon.area, "selection cannot exceed original area"

    original_area_ha = original_polygon.area / 10_000
    design_area_ha = design_polygon.area / 10_000
    remaining_area_ha = original_polygon.difference(design_polygon).area / 10_000

    print(f"original_area_ha={original_area_ha:.4f}")
    print(f"design_area_ha={design_area_ha:.4f}")
    print(f"remaining_area_ha={remaining_area_ha:.4f}")
    print(f"contained_in_original={original_polygon.contains(design_polygon)}")
    print(f"check: design + remaining == original -> "
          f"{abs((design_area_ha + remaining_area_ha) - original_area_ha) < 1e-9}")
    return original_polygon


def demo_module5_multiple_partial_areas(original_polygon):
    print("\n=== Module 5 demo: multiple non-overlapping partial areas ===")
    min_x, min_y, _, _ = original_polygon.bounds
    # Design A: a 50 m-wide strip (~0.50 ha); Design B: the next 31 m-wide
    # strip (~0.31 ha) -- adjacent, not overlapping, both contained.
    design_a = Polygon([
        (min_x, min_y), (min_x + 50, min_y),
        (min_x + 50, min_y + 100), (min_x, min_y + 100),
    ])
    design_b = Polygon([
        (min_x + 50, min_y), (min_x + 81, min_y),
        (min_x + 81, min_y + 100), (min_x + 50, min_y + 100),
    ])
    overlap_area = design_a.intersection(design_b).area
    assert overlap_area == 0, "designs must not overlap"
    assert original_polygon.contains(design_a) and original_polygon.contains(design_b)

    total_designed_ha = (design_a.area + design_b.area) / 10_000
    remaining_ha = original_polygon.difference(design_a.union(design_b)).area / 10_000

    print(f"design_a_area_ha={design_a.area / 10_000:.4f}")
    print(f"design_b_area_ha={design_b.area / 10_000:.4f}")
    print(f"overlap_area_sqm={overlap_area}")
    print(f"total_designed_ha={total_designed_ha:.4f}")
    print(f"remaining_ha={remaining_ha:.4f}")


if __name__ == "__main__":
    demo_module1_2_fetch()
    original = demo_module4_partial_selection()
    demo_module5_multiple_partial_areas(original)
    print("\nAll demo assertions passed: containment, non-overlap, and every area figure "
          "computed from real Shapely/pyproj geometry, not typed/subtracted scalars.")
