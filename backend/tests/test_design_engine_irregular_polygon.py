"""Closes a real coverage gap PHASE_A_REPOSITORY_AUDIT.md found: no test
exercised design_engine.generate_design() against a non-rectangular
polygon, and none asserted total_lateral_length_m (the real Shapely-
clipped sum) at all -- only the rectangular-field "suggested" estimate was
checked anywhere in this suite, despite DESIGN_ENGINE.md claiming correct
irregular-polygon clipping as the engine's whole point.

Uses a right triangle, W=100m, H=83m, row_spacing=10m, because the
numbers are deliberately chosen so the real clipped total and the naive
Area/row_spacing estimate do NOT coincide (a right triangle with rows
that exactly tile its height makes the midpoint-Riemann-sum equal to the
integral by a mathematical coincidence for certain H/row_spacing pairs --
H=83 avoids that, so a genuine difference between the two numbers proves
real per-row clipping happened, not just the naive estimate being echoed
back).
"""
import math

from app.services.design_engine import generate_design

W = 100.0
H = 83.0
ROW_SPACING = 10.0


def _expected_total_lateral_length() -> float:
    """Independently derives the expected clipped length: for a right
    triangle with the right angle at the origin, legs along X (length W)
    and Y (length H), the hypotenuse is x/W + y/H = 1, so the triangle's
    width at height y is W*(1 - y/H). Sum that over every row-centre y the
    engine actually samples (y = row_spacing/2, 3*row_spacing/2, ... while
    y < H) -- computed here from first principles, not copied from the
    engine's own output."""
    total = 0.0
    y = ROW_SPACING / 2
    while y < H:
        total += W * (1 - y / H)
        y += ROW_SPACING
    return total


def test_lateral_generation_clips_to_irregular_polygon_not_the_naive_estimate():
    triangle_points_m = [(0.0, 0.0), (W, 0.0), (0.0, H)]

    result = generate_design(
        points_m=triangle_points_m,
        row_spacing_m=ROW_SPACING,
        plant_spacing_m=0.6,
        orientation_mode="horizontal",  # pins rows to the X axis so the math above applies directly
        lateral_max_length_m=1000.0,  # large enough that nothing splits
        submain_count=1,
    )

    expected_total = _expected_total_lateral_length()
    assert abs(result.total_lateral_length_m - expected_total) < 0.05

    # The naive rectangle-style estimate (Area / row_spacing) is a
    # DIFFERENT number for this shape -- proving the engine actually
    # clipped each row to the real triangle boundary rather than silently
    # falling back to (or coincidentally matching) the simple estimate.
    naive_estimate = (0.5 * W * H) / ROW_SPACING
    assert abs(result.total_lateral_length_m - naive_estimate) > 0.1

    # 8 rows fit strictly below y=83 at spacing 10 starting at y=5.
    assert len(result.laterals) == 8

    # Every lateral must lie within the triangle's own bounding box --
    # the real regression this test exists to catch is a lateral bleeding
    # outside the polygon.
    for lat in result.laterals:
        for x, y in lat.points:
            assert -1e-6 <= x <= W + 1e-6
            assert -1e-6 <= y <= H + 1e-6

    # Rows closer to the apex (higher y) must be shorter than rows near
    # the base -- the one geometric property that would be impossible if
    # the engine were just drawing full-width rows (i.e. treating this
    # like a rectangle).
    lengths_by_y = sorted(result.laterals, key=lambda lat: min(p[1] for p in lat.points))
    assert lengths_by_y[0].length_m > lengths_by_y[-1].length_m


def test_lateral_generation_on_a_true_rectangle_still_matches_full_width_rows():
    """Sanity check the other direction: a plain rectangle must still
    produce full-width rows (the documented, already-tested common case),
    so this new irregular-polygon coverage doesn't come at the cost of
    silently changing the rectangular behaviour other tests rely on."""
    rect_points_m = [(0.0, 0.0), (100.0, 0.0), (100.0, 60.0), (0.0, 60.0)]
    result = generate_design(
        points_m=rect_points_m,
        row_spacing_m=10.0,
        plant_spacing_m=0.6,
        orientation_mode="horizontal",
        lateral_max_length_m=1000.0,
        submain_count=1,
    )
    assert len(result.laterals) == 6
    for lat in result.laterals:
        assert math.isclose(lat.length_m, 100.0, rel_tol=1e-6)
    assert math.isclose(result.total_lateral_length_m, 600.0, rel_tol=1e-6)
    # For a rectangle the clipped total and the naive estimate DO coincide.
    assert math.isclose(result.total_lateral_length_m, result.suggested_lateral_length_m, rel_tol=1e-6)
