"""Closed and fitted splines, conics, and the curves of a 3D sketch."""
import pytest

from fusion2solidcraft.sketch_geometry import clamped
from sketch_fixtures import built, fixture_sketch, messages, params_of


def test_a_closed_spline_becomes_a_clamped_spline_that_ends_where_it_starts():
    record, params = fixture_sketch("sketch_splines", 0)
    made = built(record, params)
    spline, = params_of(made, "sketch.spline.control_knots")
    n, degree, knots = len(spline["points"]), spline["degree"], spline["knots"]
    assert spline["points"][0] == spline["points"][-1]
    assert len(knots) == n + degree + 1
    assert len(set(knots[:degree + 1])) == 1 == len(set(knots[-degree - 1:]))
    assert messages(made) == []


def test_a_spline_that_is_not_periodic_keeps_its_geometry():
    record, _ = fixture_sketch("sketch_splines", 2)
    for c in record["curves"]:
        assert clamped(c["geometry"]) == c["geometry"]


def test_a_smooth_constraint_is_a_curvature_constraint():
    made = built(*fixture_sketch("sketch_splines", 2))
    assert params_of(made, "sketch.constraint.curvature") == [{"a": "s1", "b": "f_c2"}]


def test_a_conic_keeps_its_apex_and_rho():
    record, params = fixture_sketch("sketch_splines", 4)
    made = built(record, params)
    conic, = params_of(made, "sketch.conic")
    assert conic["start"] == "f_c0.start" and conic["end"] == "f_c0.end"
    assert conic["apex"] == [100.0, 25.0] and conic["rho"] == pytest.approx(0.65)


def test_curves_that_leave_the_plane_are_drawn_in_space():
    made = built(*fixture_sketch("sketch_3d", 0))
    assert made.out.steps[1] == {"command": "sketch.options", "params": {"sketch_3d": True}}
    assert [p["points"] for p in params_of(made, "sketch.line3d")] == [
        [[0.0, 0.0, 0.0], [20.0, 0.0, 10.0]], [[20.0, 0.0, 10.0], [20.0, 20.0, 20.0]]]
    assert len(params_of(made, "sketch.spline3d")[0]["points"]) == 49
    assert len(params_of(made, "sketch.circle.center")) == 1
    assert len(messages(made)) == 1 and "not its exact form" in messages(made)[0]


def test_a_refused_curve_in_space_is_a_loss():
    record, params = fixture_sketch("sketch_3d", 0)
    made = built(record, params, refused={("space", "c0"): "no"})
    assert len(params_of(made, "sketch.line3d")) == 1
    assert any("c0 is not drawn: no" in m for m in messages(made))


def test_a_refused_spline_in_space_uses_up_no_id():
    record, params = fixture_sketch("sketch_3d", 0)
    spline = next(c for c in record["curves"] if "control_points" in c["geometry"])
    record["curves"].append({**spline, "id": "z"})
    made = built(record, params, refused={("space", spline["id"]): "no"})
    assert made.ids.curve_map()["z"] == "w1"


def test_a_construction_line_in_space_is_a_loss():
    record, params = fixture_sketch("sketch_3d", 0)
    record["curves"][0]["construction"] = True
    assert any("c0" in m and "normal curve" in m for m in messages(built(record, params)))


def test_an_arc_in_space_goes_through_its_middle():
    from fusion2solidcraft.sketch_space import space_step
    from scbundles import IDENTITY
    from sketch_records import curve
    arc = curve("a", "SketchArc", {"center": [0, 0, 1], "radius": 1, "normal": [0, -1, 0], "reference_vector": [1, 0, 0],
                                   "start_angle": 0, "end_angle": 3.141592653589793, "start": [1, 0, 1], "end": [-1, 0, 1]})
    params = space_step(arc, "f_a", IDENTITY)["params"]
    assert params["start"] == [10.0, 0.0, 10.0] and params["end"] == [-10.0, 0.0, 10.0]
    assert params["through"] == pytest.approx([0.0, 0.0, 20.0])
