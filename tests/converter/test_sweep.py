"""Sweep to solid.sweep: the profile, the path, the orientation, the twist, the taper and the distances."""
import math

import pytest

from fusion2solidcraft.context import BodyMap
from face_ops_support import BODY_TOKEN
from scfakes import FakeSession
from scshapes import Box, box_mm, box_topology
from sweep_support import CIRCLE, LINE, curve, expr, params, refused, sweep


def test_plain_sweep(make_bundle):
    assert params(make_bundle, sweep()) == {"name": "Sweep1", "sketch": "Sketch1", "profiles": [0],
                                            "exact_regions": True, "path_sketch": 17, "path": ["s1"], "operation": "new"}


def test_curves_of_two_sketches_name_their_sketch(make_bundle):
    p = params(make_bundle, sweep(path=[curve(1, "c1"), curve(2, "c0")]))
    assert (p["path_sketch"], p["path"]) == (17, ["s2", {"sketch": 19, "curve": "r1"}])


def test_edges_of_a_body_are_the_path(make_bundle):
    box = Box(0, 0, 0, 20, 10, 5)
    session = FakeSession({"Body1": box_mm(box)}, {"Body1": box_topology("Body1", box)})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    edge = {"kind": "edge", "body_token": BODY_TOKEN, "point_cm": [1.0, 0.0, 0.0], "curve": "Line3D", "length_cm": 2.0}
    p = params(make_bundle, sweep(path=[edge]), session=session, bodies=bodies)
    assert (p["path_body"], p["path_edges"]) == ("Body1", [[10.0, 0.0, 0.0]])
    assert "path" not in p and "path_sketch" not in p


def test_parallel_orientation(make_bundle):
    assert params(make_bundle, sweep(orientation="Parallel"))["orientation"] == "parallel"


def test_twist_keeps_the_expression_and_sign(make_bundle):
    assert params(make_bundle, sweep(twist_angle=expr("30 deg", 0.5236)))["twist"] == "30 deg"
    assert params(make_bundle, sweep(twist_angle=expr("-turn", -0.5236)))["twist"] == "-turn"


def test_taper_of_a_circle_on_a_line_is_a_scale(make_bundle):
    angle = math.radians(5)
    p = params(make_bundle, sweep(taper_angle=expr("5 deg", angle), path_line=LINE, taper_circle=CIRCLE))
    assert float(p["scale"]) == pytest.approx(1 + 4 * math.tan(angle) / 0.5)
    assert "twist" not in p


def test_negative_taper_narrows(make_bundle):
    angle = math.radians(-3)
    p = params(make_bundle, sweep(taper_angle=expr("-3 deg", angle), path_line=LINE,
                                  taper_circle={"center_cm": [4, 0, 0], "radius_cm": 0.5}))
    assert float(p["scale"]) == pytest.approx(1 + 4 * math.tan(angle) / 0.5)


@pytest.mark.parametrize("over", [
    dict(path_line=None, taper_circle=CIRCLE),
    dict(path_line=LINE, taper_circle=None),
    dict(path_line=LINE, taper_circle={"center_cm": [2, 0, 0], "radius_cm": 0.5}),
])
def test_taper_without_a_circle_at_the_end_of_a_line_falls_back(make_bundle, over):
    assert "taper" in refused(make_bundle, sweep(taper_angle=expr("5 deg", 0.0873), **over))


def test_taper_that_closes_the_profile_falls_back(make_bundle):
    over = dict(taper_angle=expr("-10 deg", math.radians(-10)), path_line=LINE, taper_circle=CIRCLE)
    assert "taper" in refused(make_bundle, sweep(**over))


@pytest.mark.parametrize("over", [dict(twist_angle=expr("30 deg", 0.5236)),
                                  dict(taper_angle=expr("5 deg", 0.0873), path_line=LINE, taper_circle=CIRCLE)])
def test_twist_or_taper_on_both_sides_falls_back(make_bundle, over):
    assert "both sides" in refused(make_bundle, sweep(distance_two=expr("1", 1.0), **over))


def test_whole_path_on_both_sides_converts(make_bundle):
    assert "path" in params(make_bundle, sweep(distance_two=expr("1", 1.0)))


def test_closed_path_has_no_second_distance(make_bundle):
    assert "path" in params(make_bundle, sweep(distance_two=expr("0", 0.0), path_closed=True))


@pytest.mark.parametrize("over", [dict(distance_one=expr("0.5", 0.5)), dict(distance_two=expr("0.25", 0.25)),
                                  dict(distance_one=expr("0.5", 0.5), path_closed=True)])
def test_part_of_the_path_falls_back(make_bundle, over):
    assert "distance along" in refused(make_bundle, sweep(**over))
