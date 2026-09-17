"""Server-side geometry: lat/lon corners -> local metric frame, area, lengths.

Never approximate cadastral/field geometry in JavaScript alone (Section 35).
All area/length/orientation math for a farmer's field happens here, using
Shapely for planar geometry and pyproj for a correct local UTM projection.
"""
from __future__ import annotations

from dataclasses import dataclass

from pyproj import Transformer
from shapely.geometry import Polygon


def _utm_epsg_for_lonlat(lon: float, lat: float) -> int:
    zone = int((lon + 180) / 6) + 1
    return (32600 if lat >= 0 else 32700) + zone


@dataclass
class ProjectedField:
    points_m: list[tuple[float, float]]  # (x_m, y_m) in local UTM frame
    epsg: int
    polygon: Polygon | None  # None if fewer than 3 usable points


def project_corners(corners: list[dict]) -> ProjectedField:
    """corners: list of {"latitude": float, "longitude": float, ...} in click order."""
    if not corners:
        return ProjectedField(points_m=[], epsg=0, polygon=None)

    lons = [c["longitude"] for c in corners]
    lats = [c["latitude"] for c in corners]
    centroid_lon = sum(lons) / len(lons)
    centroid_lat = sum(lats) / len(lats)
    epsg = _utm_epsg_for_lonlat(centroid_lon, centroid_lat)

    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    points_m = [transformer.transform(lon, lat) for lon, lat in zip(lons, lats)]

    polygon = Polygon(points_m) if len(points_m) >= 3 else None
    return ProjectedField(points_m=points_m, epsg=epsg, polygon=polygon)


def field_area_ha(field: ProjectedField) -> float | None:
    if field.polygon is None or not field.polygon.is_valid or field.polygon.area == 0:
        return None
    return round(field.polygon.area / 10000.0, 4)


def side_lengths_m(field: ProjectedField) -> list[float]:
    """Distance between consecutive corners (closing the loop)."""
    pts = field.points_m
    if len(pts) < 2:
        return []
    lengths = []
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        lengths.append(round(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5, 3))
    return lengths


def bounding_dimensions_m(field: ProjectedField) -> tuple[float, float] | None:
    """(width, height) of the axis-aligned bounding box in the projected frame."""
    if not field.points_m:
        return None
    xs = [p[0] for p in field.points_m]
    ys = [p[1] for p in field.points_m]
    return round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3)
