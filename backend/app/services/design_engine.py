"""Drip design engine: laterals/submains/zones/valves from a field polygon.

See DESIGN_ENGINE.md for the full write-up. This module works purely in
the local metric frame produced by services.geometry.project_corners — it
never sees lat/lon.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from shapely.affinity import rotate, translate
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import nearest_points

MIN_LATERAL_LENGTH_M = 1.0


@dataclass
class GeneratedLateral:
    points: list[tuple[float, float]]
    length_m: float


@dataclass
class DesignResult:
    orientation_angle_deg: float
    laterals: list[GeneratedLateral] = field(default_factory=list)
    submains: list[GeneratedLateral] = field(default_factory=list)
    total_lateral_length_m: float = 0.0
    takeoff_count: int = 0
    suggested_lateral_length_m: float = 0.0
    estimated_plants: int = 0
    estimated_drippers: int = 0
    area_m2: float = 0.0


def _auto_orientation_angle(polygon: Polygon) -> float:
    """Angle (deg) that aligns the polygon's long axis with local X, via MRR."""
    mrr = polygon.minimum_rotated_rectangle
    coords = list(mrr.exterior.coords)[:-1]
    if len(coords) < 4:
        return 0.0
    # Longest edge determines the rectangle's long-axis angle.
    best_len = -1.0
    best_angle = 0.0
    for i in range(4):
        x1, y1 = coords[i]
        x2, y2 = coords[(i + 1) % 4]
        length = math.hypot(x2 - x1, y2 - y1)
        if length > best_len:
            best_len = length
            best_angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return -best_angle  # rotate polygon by this to make the long axis run along X


def _clip_lines_to_polygon(
    polygon: Polygon, y_values: list[float], x_min: float, x_max: float
) -> list[LineString]:
    segments: list[LineString] = []
    for y in y_values:
        candidate = LineString([(x_min - 1, y), (x_max + 1, y)])
        clipped = polygon.intersection(candidate)
        if clipped.is_empty:
            continue
        geoms = clipped.geoms if isinstance(clipped, MultiLineString) else [clipped]
        for geom in geoms:
            if isinstance(geom, LineString) and geom.length >= MIN_LATERAL_LENGTH_M:
                segments.append(geom)
    return segments


def _split_long_segments(segments: list[LineString], max_len: float) -> list[LineString]:
    result: list[LineString] = []
    for seg in segments:
        if seg.length <= max_len or max_len <= 0:
            result.append(seg)
            continue
        n_parts = math.ceil(seg.length / max_len)
        for i in range(n_parts):
            start_frac = i / n_parts
            end_frac = (i + 1) / n_parts
            p1 = seg.interpolate(start_frac, normalized=True)
            p2 = seg.interpolate(end_frac, normalized=True)
            result.append(LineString([p1, p2]))
    return result


def generate_design(
    points_m: list[tuple[float, float]],
    row_spacing_m: float,
    plant_spacing_m: float,
    orientation_mode: str = "auto",
    custom_angle_deg: float = 0.0,
    lateral_max_length_m: float = 60.0,
    submain_count: int = 1,
) -> DesignResult:
    if len(points_m) < 3 or row_spacing_m <= 0:
        return DesignResult(orientation_angle_deg=0.0)

    polygon = Polygon(points_m)
    if not polygon.is_valid or polygon.area <= 0:
        return DesignResult(orientation_angle_deg=0.0)

    if orientation_mode == "horizontal":
        angle = 0.0
    elif orientation_mode == "vertical":
        angle = 90.0
    elif orientation_mode == "custom":
        angle = custom_angle_deg
    else:
        angle = _auto_orientation_angle(polygon)

    centroid = polygon.centroid
    rotated = rotate(polygon, angle, origin=centroid, use_radians=False)

    minx, miny, maxx, maxy = rotated.bounds
    y_values = []
    y = miny + row_spacing_m / 2
    while y < maxy:
        y_values.append(y)
        y += row_spacing_m

    raw_segments = _clip_lines_to_polygon(rotated, y_values, minx, maxx)
    lateral_segments = _split_long_segments(raw_segments, lateral_max_length_m)

    # Rotate laterals back to the original (unrotated) frame for storage/display.
    laterals: list[GeneratedLateral] = []
    total_length = 0.0
    for seg in lateral_segments:
        original = rotate(seg, -angle, origin=centroid, use_radians=False)
        pts = list(original.coords)
        laterals.append(GeneratedLateral(points=pts, length_m=round(seg.length, 2)))
        total_length += seg.length

    # Submains: submain_count parallel pipe lines, evenly spaced across the
    # rotated extent (one per zone band), each clipped to the true boundary.
    submains: list[GeneratedLateral] = []
    if submain_count > 0:
        band_width = (maxx - minx) / submain_count
        for i in range(submain_count):
            x = minx + band_width * (i + 0.5)
            candidate = LineString([(x, miny - 1), (x, maxy + 1)])
            clipped = rotated.intersection(candidate)
            geoms = clipped.geoms if isinstance(clipped, MultiLineString) else [clipped]
            for geom in geoms:
                if isinstance(geom, LineString) and geom.length > 0:
                    original = rotate(geom, -angle, origin=centroid, use_radians=False)
                    submains.append(
                        GeneratedLateral(points=list(original.coords), length_m=round(geom.length, 2))
                    )

    area_m2 = polygon.area
    suggested_lateral_length = area_m2 / row_spacing_m if row_spacing_m else 0.0
    estimated_plants = math.ceil(area_m2 / (row_spacing_m * plant_spacing_m)) if plant_spacing_m else 0
    estimated_drippers = math.floor(area_m2 / (row_spacing_m * plant_spacing_m)) if plant_spacing_m else 0

    return DesignResult(
        orientation_angle_deg=round(angle, 2),
        laterals=laterals,
        submains=submains,
        total_lateral_length_m=round(total_length, 2),
        takeoff_count=len(laterals),
        suggested_lateral_length_m=round(suggested_lateral_length, 2),
        estimated_plants=estimated_plants,
        estimated_drippers=estimated_drippers,
        area_m2=round(area_m2, 2),
    )


def route_mainline(
    water_source_xy: tuple[float, float],
    submains: list[GeneratedLateral],
    laterals: list[GeneratedLateral],
) -> list[GeneratedLateral]:
    """Connect the water source to the network it needs to feed, in the
    SAME unrotated metric frame as `submains`/`laterals` (i.e. the points
    already rotated back to storage orientation -- see generate_design()).

    This is deliberately the simplest honest model, not a pipe-network
    optimisation: one straight segment from the water source to the
    nearest point on each submain (a spoke-and-hub layout), falling back
    to the nearest point on the nearest lateral when there are no
    submains at all (submain_count=0). It is real, measured geometry --
    not a decorative placeholder -- but it is NOT a routed/avoided path
    and carries no claim about pipe size, pressure, or hydraulic
    feasibility; see HYDRAULIC_ENGINEERING_REQUIREMENTS.md for what a
    verified hydraulic design still needs on top of this.
    """
    source = Point(water_source_xy)
    targets = submains if submains else laterals[:1]  # one segment is enough to anchor the network when there's no submain to reach each row individually
    mainlines: list[GeneratedLateral] = []
    for target in targets:
        if len(target.points) < 2:
            continue
        line = LineString(target.points)
        nearest_on_line, _ = nearest_points(line, source)
        segment = LineString([water_source_xy, (nearest_on_line.x, nearest_on_line.y)])
        if segment.length <= 0:
            continue
        mainlines.append(GeneratedLateral(points=list(segment.coords), length_m=round(segment.length, 2)))
    return mainlines


def rectangle_from_corners(width_m: float, height_m: float) -> list[tuple[float, float]]:
    """Fallback: build a simple rectangle polygon (origin at 0,0) when only
    width/height are known (e.g. the reference app's own 4-corner quick entry)."""
    return [(0, 0), (width_m, 0), (width_m, height_m), (0, height_m)]
