import math
from typing import NamedTuple, Tuple

import pytest

from fusion2solidcraft.sketches import sketch_steps
from sketch_records import PMAP, commands, curve, offset_params, sketch


class Ellipse(NamedTuple):
    """The ellipse of an elliptical arc, in cm: its center, the direction of the major axis, the two radii and the normal."""

    center: Tuple[float, float] = (1.0, 2.0)
    major: Tuple[float, float] = (1.0, 0.0)
    a: float = 2.0
    b: float = 1.0
    normal: Tuple[float, float, float] = (0, 0, 1)


def elliptical_arc(start, end, ellipse=Ellipse()):
    """A SketchEllipticalArc record in cm, with the recorded start and end points computed from the angles."""
    cx, cy = ellipse.center
    ux, uy = ellipse.major
    a, b, normal = ellipse.a, ellipse.b, ellipse.normal
    sign = 1.0 if normal[2] >= 0 else -1.0
    vx, vy = -uy * sign, ux * sign

    def at(t):
        return [cx + a * math.cos(t) * ux + b * math.sin(t) * vx, cy + a * math.cos(t) * uy + b * math.sin(t) * vy, 0.0]

    geometry = {
        "center": [cx, cy, 0.0], "normal": list(normal), "major_axis": [ux, uy, 0.0], "major_radius": a,
        "minor_radius": b, "start_angle": start, "end_angle": end, "start": at(start), "end": at(end),
    }
    return curve("ea", "SketchEllipticalArc", geometry), at


def arc_step(record):
    steps, losses = sketch_steps(2, sketch([record]), PMAP)
    assert losses == []
    assert commands(steps) == ["sketch.create", "sketch.spline.control_knots", "sketch.finish"]
    return steps[1]["params"]


def mm(point):
    return [point[0] * 10, point[1] * 10]


def span_midpoints(params):
    """Each rational quadratic span of the spline at its own t = 0.5, where the Bernstein weights are 1/4, 1/2, 1/4."""
    pts, w = params["points"], params["weights"]
    out = []
    for i in range(0, len(pts) - 1, 2):
        basis = [0.25 * w[i], 0.5 * w[i + 1], 0.25 * w[i + 2]]
        out.append([sum(b * p[k] for b, p in zip(basis, pts[i:i + 3])) / sum(basis) for k in range(2)])
    return out


def ellipse_midpoints(at, start, sweep, spans):
    """The ellipse points at the middle angle of each of `spans` equal spans, in mm."""
    return [mm(at(start + (i + 0.5) * sweep / spans)) for i in range(spans)]


def test_elliptical_arc_is_rational_quadratic():
    record, at = elliptical_arc(0.0, math.pi / 2)
    params = arc_step(record)
    assert params["degree"] == 2
    assert len(params["points"]) == 3
    assert params["weights"] == pytest.approx([1, math.cos(math.pi / 4), 1])
    assert params["knots"] == [0, 0, 0, 1, 1, 1]
    assert params["points"][0] == pytest.approx(mm(at(0.0)), abs=1e-9)
    # The middle control point of a 90 degree span from the major axis is the corner (cx + a, cy + b) of the box.
    assert params["points"][1] == pytest.approx(mm([1.0 + 2.0, 2.0 + 1.0]), abs=1e-9)
    assert params["points"][2] == pytest.approx(mm(at(math.pi / 2)), abs=1e-9)
    assert span_midpoints(params) == [pytest.approx(p, abs=1e-9) for p in ellipse_midpoints(at, 0.0, math.pi / 2, 1)]


def test_elliptical_arc_spans_at_most_90_degrees():
    record, at = elliptical_arc(0.0, math.radians(200))
    params = arc_step(record)
    mid = math.cos(math.radians(200) / 3 / 2)
    assert len(params["points"]) == 7
    assert params["knots"] == [0, 0, 0, 1, 1, 2, 2, 3, 3, 3]
    assert params["weights"] == pytest.approx([1, mid, 1, mid, 1, mid, 1])
    expected = ellipse_midpoints(at, 0.0, math.radians(200), 3)
    assert span_midpoints(params) == [pytest.approx(p, abs=1e-9) for p in expected]


def test_elliptical_arc_wraps_two_pi():
    start, end = 5.963557816826171, 7.418917746441992
    ellipse = Ellipse(center=(0.9532790149701179, -0.58386840337352), major=(-0.9309575239014576, -0.3651274964875519),
                      a=0.03554998117390791, b=0.03)
    record, at = elliptical_arc(start, end, ellipse)
    g = record["geometry"]
    params = arc_step(record)
    assert params["points"][0] == pytest.approx(mm(g["start"]), abs=1e-6)
    assert params["points"][-1] == pytest.approx(mm(g["end"]), abs=1e-6)
    assert span_midpoints(params) == [pytest.approx(p, abs=1e-9) for p in ellipse_midpoints(at, start, end - start, 1)]


def test_elliptical_arc_with_downward_normal_runs_the_recorded_way():
    record, at = elliptical_arc(0.5, 2.0, Ellipse(normal=(0, 0, -1)))
    g = record["geometry"]
    params = arc_step(record)
    assert params["points"][0] == pytest.approx(mm(g["start"]), abs=1e-6)
    assert params["points"][-1] == pytest.approx(mm(g["end"]), abs=1e-6)
    assert span_midpoints(params) == [pytest.approx(p, abs=1e-9) for p in ellipse_midpoints(at, 0.5, 1.5, 1)]


@pytest.mark.parametrize("normal", [(0, 0, 1), (0, 0, -1)])
def test_offset_of_an_elliptical_arc_takes_its_side_on_the_curve(normal):
    parent, _ = elliptical_arc(0.2, 1.4, Ellipse(normal=normal))
    child, at = elliptical_arc(0.2, 1.4, Ellipse(a=2.3, b=1.3, normal=normal))
    parent["id"], child["id"] = "ep", "ec"
    record = sketch([parent, child], constraints=[{"type": "OffsetConstraint", "entities": ["ep", "ec"]}],
                    dimensions=[{"type": "SketchOffsetDimension", "entities": ["ep", "ec"], "expression": "3",
                                 "value": 0.3}])
    steps, _ = sketch_steps(2, record, PMAP)
    assert offset_params(steps)[0]["side"] == pytest.approx(mm(at(0.8)), abs=1e-9)


def test_offset_of_an_ellipse_takes_its_side_on_the_curve():
    def ellipse(cid, a, b):
        return curve(cid, "SketchEllipse", {"center": [1, 2, 0], "major_axis": [0, 3, 0], "major_radius": a,
                                            "minor_radius": b})

    record = sketch([ellipse("ep", 2.0, 1.0), ellipse("ec", 2.3, 1.3)],
                    constraints=[{"type": "OffsetConstraint", "entities": ["ep", "ec"]}],
                    dimensions=[{"type": "SketchOffsetDimension", "entities": ["ep", "ec"], "expression": "3",
                                 "value": 0.3}])
    steps, _ = sketch_steps(2, record, PMAP)
    assert offset_params(steps)[0]["side"] == pytest.approx(mm([1.0, 2.0 + 2.3]), abs=1e-9)


def test_elliptical_arc_center_constraint_is_dropped_and_end_constraint_kept():
    record, _ = elliptical_arc(0.0, math.pi / 2)
    line = curve("l1", "SketchLine", {"start": [3, 2, 0], "end": [4, 2, 0]})
    constraints = [
        {"type": "CoincidentConstraint", "entities": ["ea.center", "l1.start"]},
        {"type": "CoincidentConstraint", "entities": ["ea.end", "l1.start"]},
    ]
    steps, losses = sketch_steps(2, sketch([record, line], constraints=constraints), PMAP)
    coincident = [s["params"] for s in steps if s["command"] == "sketch.constraint.coincident"]
    assert len(coincident) == 1 and coincident[0]["a"] == "s1.end"
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


def test_full_ellipse_is_closed():
    record, _ = elliptical_arc(0.0, 2 * math.pi)
    params = arc_step(record)
    assert len(params["points"]) == 9
    assert params["points"][0] == pytest.approx(params["points"][-1], abs=1e-9)
    assert params["knots"] == [0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 4]


@pytest.mark.parametrize("excess", [1e-8, -1e-8, 1e-7])
def test_sweep_that_is_two_pi_within_rounding_is_a_full_ellipse(excess):
    record, _ = elliptical_arc(0.0, 2 * math.pi + excess)
    params = arc_step(record)
    assert len(params["points"]) == 9
    assert params["points"][0] == pytest.approx(params["points"][-1], abs=1e-6)
