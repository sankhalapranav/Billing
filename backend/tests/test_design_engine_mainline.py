"""Unit tests for design_engine.route_mainline() -- a straight,
nearest-point connection from the water source to each submain (or to
the nearest lateral when there are no submains). Pure geometry, checked
against hand-computed expected distances.
"""
import math

from app.services.design_engine import GeneratedLateral, route_mainline


def test_mainline_connects_to_nearest_point_on_a_single_submain():
    # A vertical submain running from (10, 0) to (10, 100); water source
    # sitting 5m to the west of its midpoint.
    submain = GeneratedLateral(points=[(10.0, 0.0), (10.0, 100.0)], length_m=100.0)
    water_source = (5.0, 50.0)

    mainlines = route_mainline(water_source, submains=[submain], laterals=[])

    assert len(mainlines) == 1
    # Nearest point on the submain to (5, 50) is (10, 50) -- a straight 5m hop.
    assert mainlines[0].length_m == 5.0
    assert mainlines[0].points[0] == water_source
    assert mainlines[0].points[-1] == (10.0, 50.0)


def test_mainline_connects_to_each_submain_independently():
    submain_a = GeneratedLateral(points=[(0.0, 0.0), (0.0, 50.0)], length_m=50.0)
    submain_b = GeneratedLateral(points=[(40.0, 0.0), (40.0, 50.0)], length_m=50.0)
    water_source = (20.0, 0.0)

    mainlines = route_mainline(water_source, submains=[submain_a, submain_b], laterals=[])

    assert len(mainlines) == 2
    lengths = sorted(ml.length_m for ml in mainlines)
    # Nearest point on each submain to (20, 0) is its own (x, 0) end -- 20m each way.
    assert lengths == [20.0, 20.0]


def test_mainline_falls_back_to_nearest_lateral_when_no_submains():
    lateral = GeneratedLateral(points=[(0.0, 30.0), (100.0, 30.0)], length_m=100.0)
    water_source = (0.0, 0.0)

    mainlines = route_mainline(water_source, submains=[], laterals=[lateral])

    assert len(mainlines) == 1
    assert mainlines[0].length_m == 30.0  # nearest point is (0, 30), straight up


def test_mainline_is_empty_with_no_submains_and_no_laterals():
    assert route_mainline((0.0, 0.0), submains=[], laterals=[]) == []


def test_mainline_skips_zero_length_segment_when_source_is_on_the_line():
    submain = GeneratedLateral(points=[(10.0, 0.0), (10.0, 100.0)], length_m=100.0)
    water_source = (10.0, 50.0)  # exactly on the submain

    mainlines = route_mainline(water_source, submains=[submain], laterals=[])

    assert mainlines == []
