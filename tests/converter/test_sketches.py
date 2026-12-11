import math

import pytest

from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.launch import open_session
from fusion2solidcraft.sketch_offsets import OffsetSteps
from fusion2solidcraft.sketches import offset_key, sketch_build, sketch_steps

IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
PMAP = ParamMap(
    [{"name": "wall", "kind": "user", "expression": "2 mm", "value": 0.2, "unit": "mm", "owner": None, "role": None}]
)


def curve(cid, ctype, geometry, **extra):
    base = {"id": cid, "type": ctype, "construction": False, "reference": False, "geometry": geometry, "projected_from": None}
    base.update(extra)
    return base


def sketch(curves=(), points=(), constraints=(), dimensions=(), transform=None, name="Sketch1"):
    return {
        "index": 2,
        "name": name,
        "plane": {"name": "XY"},
        "transform": transform or IDENTITY,
        "curves": list(curves),
        "points": list(points),
        "constraints": list(constraints),
        "dimensions": list(dimensions),
    }


def nurbs(points, degree):
    n = len(points)
    knots = [0] * (degree + 1) + list(range(1, n - degree)) + [n - degree] * (degree + 1)
    return {"degree": degree, "control_points": points, "knots": knots, "weights": None, "periodic": False, "closed": False}


def commands(steps):
    return [s["command"] for s in steps]


def test_sketch_curve_types():
    curves = [
        curve("a", "SketchLine", {"start": [0, 0, 0], "end": [1.5, 0, 0]}),
        curve("b", "SketchArc", {"center": [0, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0], "normal": [0, 0, 1]}),
        curve("c", "SketchCircle", {"center": [2, 3, 0], "radius": 0.25}),
        curve("d", "SketchEllipse", {"center": [1, 1, 0], "major_axis": [1, 0, 0], "major_radius": 0.5, "minor_radius": 0.2}),
        curve("e", "SketchFittedSpline", nurbs([[0, 1, 0], [0.5, 1.2, 0], [1, 1, 0]], 2)),
        curve("f", "SketchControlPointSpline", nurbs([[0, 2, 0], [1, 2.5, 0], [2, 2, 0], [3, 1, 0]], 3)),
    ]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert commands(steps) == [
        "sketch.create",
        "sketch.line",
        "sketch.arc.center_point",
        "sketch.circle.center",
        "sketch.ellipse",
        "sketch.spline.control_knots",
        "sketch.spline.control_knots",
        "sketch.finish",
    ]
    create, line, arc, circle, ellipse, fit, ctrl, _ = steps
    assert create["params"]["name"] == "Sketch1"
    assert create["params"]["plane"] == {"origin": [0, 0, 0], "x_dir": [1, 0, 0], "y_dir": [0, 1, 0]}
    assert line["params"]["points"] == [[0.0, 0.0], [15.0, 0.0]]
    assert arc["params"]["center"] == [0.0, 0.0] and arc["params"]["start"] == [10.0, 0.0] and arc["params"]["end"] == [0.0, 10.0]
    assert "clockwise" not in arc["params"]
    assert circle["params"] == {"center": [20.0, 30.0], "radius": 2.5}
    assert ellipse["params"]["center"] == [10.0, 10.0]
    assert ellipse["params"]["major"] == [15.0, 10.0]
    assert ellipse["params"]["minor_radius"] == 2.0
    assert fit["params"]["points"] == [[0.0, 10.0], [5.0, 12.0], [10.0, 10.0]]
    assert fit["params"]["degree"] == 2 and fit["params"]["knots"] == [0, 0, 0, 1, 1, 1]
    assert ctrl["params"]["points"][3] == [30.0, 10.0]


def test_sketch_steps_return_curve_map():
    """Fusion curve ids map to the ids that SolidCraft gives: the converter names lines and arcs, SolidCraft numbers the
    circles, ellipses and splines per kind in creation order."""
    curves = [
        curve("a", "SketchLine", {"start": [0, 0, 0], "end": [1.5, 0, 0]}),
        curve("b", "SketchArc", {"center": [0, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0], "normal": [0, 0, 1]}),
        curve("c", "SketchCircle", {"center": [2, 3, 0], "radius": 0.25}),
        curve("d", "SketchEllipse", {"center": [1, 1, 0], "major_axis": [1, 0, 0], "major_radius": 0.5, "minor_radius": 0.2}),
        curve("e", "SketchFittedSpline", nurbs([[0, 1, 0], [0.5, 1.2, 0], [1, 1, 0]], 2)),
        curve("f", "SketchCircle", {"center": [5, 3, 0], "radius": 0.25}),
        curve("g", "SketchControlPointSpline", nurbs([[0, 2, 0], [1, 2.5, 0], [2, 2, 0], [3, 1, 0]], 3)),
        curve("h", "Text", {}),
    ]
    steps, losses, ids = sketch_build(2, sketch(curves), PMAP)
    assert ids == {"a": "f_a", "b": "f_b", "c": "c1", "d": "e1", "e": "s1", "f": "c2", "g": "s2"}
    assert (steps, losses) == sketch_steps(2, sketch(curves), PMAP)


def test_sketch_plane_comes_from_the_transform():
    moved = [0, 1, 0, 2.5, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1]
    steps, _ = sketch_steps(0, sketch(transform=moved), PMAP)
    assert steps[0]["params"]["plane"] == {"origin": [25.0, 0.0, 10.0], "x_dir": [0, 0, 1], "y_dir": [1, 0, 0]}


def test_construction_clockwise_and_unsupported_curves():
    curves = [
        curve("a", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, construction=True),
        curve("b", "SketchArc", {"center": [0, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0], "normal": [0, 0, -1]}),
        curve("t", "SketchText", {"text": "x"}),
    ]
    steps, losses = sketch_steps(7, sketch(curves), PMAP)
    assert steps[1]["params"]["construction"] is True
    assert steps[2]["params"]["clockwise"] is True
    assert [(l.code, l.index) for l in losses] == [("fusion/feature.not-supported", 7)]


def elliptical_arc(start, end, center=(1.0, 2.0), major=(1.0, 0.0), a=2.0, b=1.0, normal=(0, 0, 1)):
    """A SketchEllipticalArc record in cm, with the recorded start and end points computed from the angles."""
    cx, cy = center
    ux, uy = major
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
    record, at = elliptical_arc(
        start, end, center=(0.9532790149701179, -0.58386840337352),
        major=(-0.9309575239014576, -0.3651274964875519), a=0.03554998117390791, b=0.03,
    )
    g = record["geometry"]
    params = arc_step(record)
    assert params["points"][0] == pytest.approx(mm(g["start"]), abs=1e-6)
    assert params["points"][-1] == pytest.approx(mm(g["end"]), abs=1e-6)
    assert span_midpoints(params) == [pytest.approx(p, abs=1e-9) for p in ellipse_midpoints(at, start, end - start, 1)]


def test_elliptical_arc_with_downward_normal_runs_the_recorded_way():
    record, at = elliptical_arc(0.5, 2.0, normal=(0, 0, -1))
    g = record["geometry"]
    params = arc_step(record)
    assert params["points"][0] == pytest.approx(mm(g["start"]), abs=1e-6)
    assert params["points"][-1] == pytest.approx(mm(g["end"]), abs=1e-6)
    assert span_midpoints(params) == [pytest.approx(p, abs=1e-9) for p in ellipse_midpoints(at, 0.5, 1.5, 1)]


@pytest.mark.parametrize("normal", [(0, 0, 1), (0, 0, -1)])
def test_offset_of_an_elliptical_arc_takes_its_side_on_the_curve(normal):
    parent, _ = elliptical_arc(0.2, 1.4, normal=normal)
    child, at = elliptical_arc(0.2, 1.4, a=2.3, b=1.3, normal=normal)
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


def two_lines():
    return [
        curve("l1", "SketchLine", {"start": [0, 0, 0], "end": [2, 0, 0]}),
        curve("l2", "SketchLine", {"start": [0, 1, 0], "end": [2, 1, 0]}),
    ]


def test_mapped_constraints_and_dimensions():
    constraints = [
        {"type": "HorizontalConstraint", "entities": ["l1"]},
        {"type": "CoincidentConstraint", "entities": ["l1.start", "origin"]},
        {"type": "ParallelConstraint", "entities": ["l1", "l2"]},
        {"type": "SymmetryConstraint", "entities": ["l1.start", "l1.end", "l2"]},
    ]
    dimensions = [
        {"type": "SketchLinearDimension", "entities": ["l1"], "expression": "wall * 2", "value": 0.4},
        {"type": "SketchOffsetDimension", "entities": ["l1", "l2"], "expression": "1", "value": 0.1},
    ]
    steps, losses = sketch_steps(2, sketch(two_lines(), constraints=constraints, dimensions=dimensions), PMAP)
    assert losses == []
    body = steps[3:-1]
    assert body[0] == {"command": "sketch.constraint.horizontal", "params": {"line": "f_l1"}}
    assert body[1]["params"] == {"a": "f_l1.start", "b": "origin"}
    assert body[2]["command"] == "sketch.constraint.parallel"
    assert body[3]["params"] == {"a": "f_l1.start", "b": "f_l1.end", "line": "f_l2"}
    assert body[4]["params"] == {"entities": ["f_l1"], "value": "wall * 2"}
    assert body[5]["params"] == {"entities": ["f_l1", "f_l2"], "value": "1.0 mm"}


def offset_sketch(with_dimension=True):
    curves = [
        curve("p1", "SketchLine", {"start": [0, 0, 0], "end": [2, 0, 0]}),
        curve("o1", "SketchLine", {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}),
        curve("l9", "SketchLine", {"start": [0, 5, 0], "end": [2, 5, 0]}),
    ]
    constraints = [
        {"type": "OffsetConstraint", "entities": ["p1", "o1"]},
        {"type": "HorizontalConstraint", "entities": ["o1"]},
    ]
    dimensions = (
        [{"type": "SketchOffsetDimension", "entities": ["p1", "o1"], "expression": "wall", "value": 0.2}]
        if with_dimension
        else []
    )
    return sketch(curves, constraints=constraints, dimensions=dimensions)


def test_offset_constraint_maps_to_sketch_offset():
    steps, losses = sketch_steps(2, offset_sketch(), PMAP)
    assert losses == []
    assert commands(steps) == [
        "sketch.create",
        "sketch.line",
        "sketch.offset",
        "sketch.line",
        "sketch.constraint.horizontal",
        "sketch.finish",
    ]
    offset = steps[2]["params"]
    assert offset["curves"] == ["f_p1"]
    assert offset["distance"] == "wall"
    assert offset["side"] == [10.0, 3.0]
    assert offset["chain"] is False
    # The offset curve takes the first free line id, so a later constraint on it uses that id.
    assert steps[4]["params"] == {"line": "l1"}


def test_refused_offset_draws_the_curves_and_drops_the_constraint():
    steps, losses = sketch_steps(2, offset_sketch(), PMAP, None, {key_of_first_offset(offset_sketch())})
    assert "sketch.offset" not in commands(steps)
    assert commands(steps).count("sketch.line") == 3
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


def test_offset_without_distance_draws_the_curve_and_drops_the_constraint():
    steps, losses = sketch_steps(2, offset_sketch(with_dimension=False), PMAP)
    assert "sketch.offset" not in commands(steps)
    assert commands(steps).count("sketch.line") == 3
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


def test_unmapped_constraint_is_loss():
    constraints = [
        {"type": "RectangularPatternConstraint", "entities": ["l1", "l2"]},
        {"type": "ParallelConstraint", "entities": ["l1", "l2"]},
        {"type": "PerpendicularConstraint", "entities": ["l1", "gone"]},
    ]
    dimensions = [{"type": "SketchMysteryDimension", "entities": ["l1"], "expression": "1", "value": 0.1}]
    steps, losses = sketch_steps(4, sketch(two_lines(), constraints=constraints, dimensions=dimensions), PMAP)
    assert commands(steps).count("sketch.line") == 2
    assert commands(steps)[-2] == "sketch.constraint.parallel"
    assert commands(steps)[-1] == "sketch.finish"
    assert [(l.code, l.index) for l in losses] == [("fusion/sketch.constraint-dropped", 4)] * 3
    assert "RectangularPatternConstraint" in losses[0].message


def test_projected_curve_uses_sketch_project():
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True,
                    projected_from={"kind": "edge", "point": [0.5, 0, 0.1], "body": "tok", "token": "t"})]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert steps[1] == {"command": "sketch.project", "params": {"ref": {"edge": [5.0, 0.0, 1.0]}}}
    assert "sketch.constraint.fix" not in commands(steps)


def test_projected_curve_fixed_when_source_unresolved():
    curves = [
        curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True, projected_from=None),
        curve("q", "SketchCircle", {"center": [1, 1, 0], "radius": 0.5}, projected_from={"kind": "face", "point": [1], "body": None}),
    ]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert commands(steps)[1:] == [
        "sketch.line",
        "sketch.constraint.fix",
        "sketch.circle.center",
        "sketch.constraint.fix",
        "sketch.finish",
    ]
    assert steps[2]["params"] == {"entities": ["f_p"], "fixed": True}
    assert steps[4]["params"] == {"entities": ["c1"], "fixed": True}


def loop_offset_sketch(after):
    names = ["a", "b", "c", "d"]
    pts = [[0, 0, 0], [4, 0, 0], [4, 2, 0], [0, 2, 0]]
    curves = [curve(n, "SketchLine", {"start": pts[i], "end": pts[(i + 1) % 4]}) for i, n in enumerate(names)]
    inner = [[0.3, 0.3, 0], [3.7, 0.3, 0], [3.7, 1.7, 0], [0.3, 1.7, 0]]
    curves += [curve("o" + n, "SketchLine", {"start": inner[i], "end": inner[(i + 1) % 4]}) for i, n in enumerate(names)]
    curves += after
    constraints = [
        {"type": "Offset", "entities": names + ["o" + n for n in names]},
        {"type": "Horizontal", "entities": ["oa"]},
    ]
    dimensions = [{"type": "OffsetCurves", "entities": ["a", "oa"], "expression": "3 mm", "value": 0.3}]
    return sketch(curves, constraints=constraints, dimensions=dimensions, name="Loop")


def test_multi_curve_offset_does_not_register_child_ids():
    """SolidCraft may return other curves than the Fusion children, so a later reference to a child is dropped."""
    after = [
        curve("q", "SketchLine", {"start": [0, 5, 0], "end": [1, 5, 0]}, reference=True,
              projected_from={"kind": "edge", "point": [0.5, 5, 0], "body": None}),
        curve("g", "SketchCircle", {"center": [8, 5, 0], "radius": 0.5}),
    ]
    record = loop_offset_sketch(after)
    record["constraints"] += [
        {"type": "Horizontal", "entities": ["q"]},
        {"type": "Concentric", "entities": ["g", "g.center"]},
    ]
    steps, losses = sketch_steps(2, record, PMAP)
    assert commands(steps).count("sketch.offset") == 1
    assert commands(steps).count("sketch.constraint.horizontal") == 0
    assert "sketch.constraint.concentric" in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"] * 2
    assert "oa" in losses[0].message and "q" in losses[1].message


def test_single_curve_offset_registers_child_id():
    steps, losses = sketch_steps(2, offset_sketch(), PMAP)
    assert losses == [] and steps[4]["params"] == {"line": "l1"}


def test_curve_map_has_the_single_offset_child_and_not_the_loop_children():
    _, _, ids = sketch_build(2, offset_sketch(), PMAP)
    assert ids == {"p1": "f_p1", "o1": "l1", "l9": "f_l9"}
    _, _, loop = sketch_build(2, loop_offset_sketch([]), PMAP)
    assert loop == {"a": "f_a", "b": "f_b", "c": "f_c", "d": "f_d"}


def test_curve_map_leaves_out_projected_curves():
    source = {"kind": "edge", "point": [0.5, 0, 0], "body": None}
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True, projected_from=source),
              curve("q", "SketchLine", {"start": [0, 1, 0], "end": [1, 1, 0]})]
    steps, _, ids = sketch_build(2, sketch(curves), PMAP)
    assert "sketch.project" in commands(steps) and ids == {"q": "f_q"}


def test_only_edge_sources_are_projected_once():
    def line(cid, source):
        return curve(cid, "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True, projected_from=source)

    edge = {"kind": "edge", "point": [0.5, 0, 0], "body": None}
    curves = [
        line("a", edge),
        line("b", dict(edge)),
        line("c", {"kind": "face", "point": [0.5, 0, 0], "body": None}),
        line("d", {"kind": "vertex", "point": [0, 0, 0], "body": None}),
    ]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert commands(steps)[1:] == [
        "sketch.project",
        "sketch.line", "sketch.constraint.fix",
        "sketch.line", "sketch.constraint.fix",
        "sketch.line", "sketch.constraint.fix",
        "sketch.finish",
    ]


def test_numeric_expression_without_names_uses_the_value():
    dims = [{"type": "Linear", "entities": ["l1"], "expression": "5+5", "value": 1.0}]
    steps, _ = sketch_steps(2, sketch(two_lines(), dimensions=dims), PMAP)
    assert steps[-2]["params"]["value"] == "10.0 mm"


def two_loops(names=("a", "b", "c", "d")):
    """A square and, for each of two more squares, an inner copy: the shape of a Fusion sketch with two offsets."""
    curves, constraints = [], []
    for k, (x0, offset) in enumerate(((0, 0.3), (10, 0.5))):
        pts = [[x0, 0, 0], [x0 + 4, 0, 0], [x0 + 4, 2, 0], [x0, 2, 0]]
        inner = [[x0 + offset, offset, 0], [x0 + 4 - offset, offset, 0], [x0 + 4 - offset, 2 - offset, 0], [x0 + offset, 2 - offset, 0]]
        outer_ids = [f"{n}{k}" for n in names]
        inner_ids = [f"o{n}{k}" for n in names]
        curves += [curve(i, "SketchLine", {"start": pts[j], "end": pts[(j + 1) % 4]}) for j, i in enumerate(outer_ids)]
        curves += [curve(i, "SketchLine", {"start": inner[j], "end": inner[(j + 1) % 4]}) for j, i in enumerate(inner_ids)]
        constraints.append({"type": "Offset", "entities": outer_ids + inner_ids})
    return curves, constraints


def test_offset_dimension_without_entities_pairs_with_the_offset_constraint_in_order():
    """Fusion writes the OffsetCurves dimension of an offset with an empty entity list: the n-th one drives the n-th offset."""
    curves, constraints = two_loops()
    dimensions = [
        {"type": "OffsetCurves", "entities": [], "expression": "-3 mm", "value": -0.3},
        {"type": "OffsetCurves", "entities": [], "expression": "wall", "value": 0.5},
    ]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions), PMAP)
    offsets = [s["params"] for s in steps if s["command"] == "sketch.offset"]
    assert [o["curves"] for o in offsets] == [["f_a0", "f_b0", "f_c0", "f_d0"], ["f_a1", "f_b1", "f_c1", "f_d1"]]
    assert [o["distance"] for o in offsets] == ["-3 mm", "wall"]
    assert all("chain" not in o for o in offsets)
    assert "sketch.dimension" not in commands(steps)
    assert losses == []


def test_offset_dimensions_that_do_not_match_the_offset_constraints_are_dropped():
    """With one dimension for two offsets the order tells nothing, so no offset is guessed."""
    curves, constraints = two_loops()
    dimensions = [{"type": "OffsetCurves", "entities": [], "expression": "-3 mm", "value": -0.3}]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions), PMAP)
    assert "sketch.offset" not in commands(steps)
    assert "sketch.dimension" not in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"] * 3


def test_offset_dimensions_in_swapped_order_are_not_paired():
    """The recorded spacing of each offset (0.3 cm and 0.5 cm) must equal its dimension, or the pair is dropped."""
    curves, constraints = two_loops()
    dimensions = [
        {"type": "OffsetCurves", "entities": [], "expression": "5 mm", "value": 0.5},
        {"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3},
    ]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions), PMAP)
    assert "sketch.offset" not in commands(steps)
    assert "sketch.dimension" not in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"] * 4


def test_offset_of_a_circle_pairs_by_radius_difference():
    curves = [curve("a", "SketchCircle", {"center": [0, 0, 0], "radius": 1.0}),
              curve("b", "SketchCircle", {"center": [0, 0, 0], "radius": 0.6})]
    constraints = [{"type": "Offset", "entities": ["a", "b"]}]
    good = [{"type": "OffsetCurves", "entities": [], "expression": "-4 mm", "value": -0.4}]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=good), PMAP)
    assert commands(steps).count("sketch.offset") == 1 and losses == []
    bad = [{"type": "OffsetCurves", "entities": [], "expression": "8 mm", "value": 0.8}]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=bad), PMAP)
    assert "sketch.offset" not in commands(steps)


def test_offset_whose_recorded_child_is_trimmed_is_drawn_as_recorded():
    """SolidCraft's offset keeps the parent's extent. A child that Fusion trimmed shorter is drawn as recorded."""
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [4, 0, 0]}),
              curve("o", "SketchLine", {"start": [1, 0.3, 0], "end": [3, 0.3, 0]})]
    constraints = [{"type": "Offset", "entities": ["p", "o"]}]
    dimensions = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions), PMAP)
    assert "sketch.offset" not in commands(steps)
    assert commands(steps).count("sketch.line") == 2
    assert {l.code for l in losses} == {"fusion/sketch.constraint-dropped"}
    trimmed_listed = [{"type": "Offset", "entities": ["p", "o"], "expression": "3 mm", "value": 0.3}]
    steps, _ = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=trimmed_listed), PMAP)
    assert "sketch.offset" not in commands(steps)


@pytest.mark.parametrize("entities", [[], ["gone"]])
def test_dimension_without_a_sketch_entity_is_dropped_with_a_loss(entities):
    dims = [{"type": "SketchLinearDimension", "entities": entities, "expression": "1", "value": 0.1}]
    steps, losses = sketch_steps(2, sketch(two_lines(), dimensions=dims), PMAP)
    assert "sketch.dimension" not in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


def test_projected_curve_names_its_body_from_the_body_map():
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True,
                    projected_from={"kind": "edge", "point": [0.5, 0, 0.1], "body": "tok"})]
    steps, losses = sketch_steps(2, sketch(curves), PMAP, {"tok": "Window"}.get)
    assert losses == []
    assert steps[1]["params"] == {"ref": {"edge": [5.0, 0.0, 1.0], "body": "Window"}}


@pytest.mark.solidcraft
def test_live_loop_offset_and_later_steps(solidcraft_cli):
    after = [curve("g", "SketchCircle", {"center": [8, 5, 0], "radius": 0.5}),
             curve("h", "SketchCircle", {"center": [8, 5, 0], "radius": 0.2})]
    record = loop_offset_sketch(after)
    record["constraints"] += [{"type": "Concentric", "entities": ["g", "h"]}]
    steps, losses = sketch_steps(2, record, PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": "Loop"}}])
    finally:
        session.close()
    assert results[-1].get("solved", True)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


@pytest.mark.solidcraft
def test_live_offsets_from_dimensions_without_entities_solve(solidcraft_cli):
    curves, constraints = two_loops()
    dimensions = [
        {"type": "OffsetCurves", "entities": [], "expression": "-3 mm", "value": -0.3},
        {"type": "OffsetCurves", "entities": [], "expression": "5 mm", "value": 0.5},
    ]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions, name="Two"), PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": "Two"}}])
    finally:
        session.close()
    assert losses == []
    assert commands(steps).count("sketch.offset") == 2
    assert results[-1].get("solved", True)


@pytest.mark.solidcraft
def test_live_projected_edge_on_two_bodies_needs_and_takes_body(solidcraft_cli):
    """Two boxes share the edge at x = 10, y = 0, z = 5: SolidCraft refuses the projection unless it knows the body."""
    boxes = [
        {"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "corner": [0, 0, 0], "body_name": "A"}},
        {"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "corner": [10, 0, 0], "body_name": "B"}},
    ]
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True,
                    projected_from={"kind": "edge", "point": [1.0, 0.0, 0.5], "body": "tok"})]
    steps, losses = sketch_steps(2, sketch(curves, name="Proj"), PMAP, {"tok": "B"}.get)
    steps[0]["params"]["plane"] = "XZ"
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch(boxes)
        results = session.batch(steps)
        assert steps[1]["params"]["ref"]["body"] == "B"
        without = [dict(steps[0], params=dict(steps[0]["params"], name="Bare")),
                   {"command": "sketch.project", "params": {"ref": {"edge": [10.0, 0.0, 5.0]}}}]
        with pytest.raises(Exception, match="body"):
            session.batch(without)
    finally:
        session.close()
    assert losses == []
    assert results[1]["created"]["curves"]


@pytest.mark.solidcraft
def test_live_offset_of_one_curve_leaves_the_connected_curves_alone(solidcraft_cli):
    """Fusion's Offset of one side of a rectangle makes one curve: SolidCraft must not offset the whole chain."""
    pts = [[0, 0, 0], [4, 0, 0], [4, 2, 0], [0, 2, 0]]
    curves = [curve(f"l{i}", "SketchLine", {"start": pts[i], "end": pts[(i + 1) % 4]}) for i in range(4)]
    curves.append(curve("o", "SketchLine", {"start": [-0.3, 0, 0], "end": [-0.3, 2, 0]}))
    constraints = [{"type": "CoincidentConstraint", "entities": [f"l{i}.end", f"l{(i + 1) % 4}.start"]} for i in range(4)]
    constraints.append({"type": "Offset", "entities": ["l3", "o"]})
    dimensions = [{"type": "OffsetCurves", "entities": [], "expression": "-3 mm", "value": -0.3}]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions, name="One"), PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch(steps)
        curve_count = len(session._command("sketch.inspect", {"sketch": "One"})["curves"])
    finally:
        session.close()
    assert losses == []
    assert curve_count == 5


@pytest.mark.solidcraft
def test_live_curve_types_and_offset_ids(solidcraft_cli):
    """Every curve type draws, and the ids that the converter predicts for later steps exist in SolidCraft."""
    curves = [
        curve("a", "SketchLine", {"start": [0, 0, 0], "end": [2, 0, 0]}),
        curve("b", "SketchArc", {"center": [5, 0, 0], "start": [6, 0, 0], "end": [5, 1, 0], "normal": [0, 0, -1]}),
        curve("c", "SketchCircle", {"center": [8, 0, 0], "radius": 0.5}),
        curve("d", "SketchEllipse", {"center": [11, 0, 0], "major_axis": [1, 0, 0], "major_radius": 1, "minor_radius": 0.5}),
        curve("e", "SketchFittedSpline", nurbs([[0, 3, 0], [1, 3.5, 0], [2, 3, 0]], 2)),
        curve("f", "SketchControlPointSpline", nurbs([[4, 3, 0], [5, 4, 0], [6, 3, 0], [7, 4, 0]], 3)),
        curve("o", "SketchLine", {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}),
        curve("g", "SketchCircle", {"center": [8, 5, 0], "radius": 0.5}),
    ]
    constraints = [
        {"type": "OffsetConstraint", "entities": ["a", "o"]},
        {"type": "HorizontalConstraint", "entities": ["o"]},
        {"type": "ConcentricConstraint", "entities": ["c", "g"]},
    ]
    dimensions = [{"type": "SketchOffsetDimension", "entities": ["a", "o"], "expression": "3", "value": 0.3}]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions, name="Kinds"), PMAP)
    assert losses == []
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": "Kinds"}}])
    finally:
        session.close()
    assert results[-1].get("status", "ok") != "failed"


@pytest.mark.solidcraft
def test_live_sketch_dof(solidcraft_cli):
    """A rectangle with a corner on the origin, a width and a height solves to zero degrees of freedom."""
    pts = [[0, 0, 0], [4, 0, 0], [4, 2, 0], [0, 2, 0]]
    curves = [curve(f"l{i}", "SketchLine", {"start": pts[i], "end": pts[(i + 1) % 4]}) for i in range(4)]
    constraints = [{"type": "CoincidentConstraint", "entities": [f"l{i}.end", f"l{(i + 1) % 4}.start"]} for i in range(4)]
    constraints += [
        {"type": "HorizontalConstraint", "entities": ["l0"]},
        {"type": "HorizontalConstraint", "entities": ["l2"]},
        {"type": "VerticalConstraint", "entities": ["l1"]},
        {"type": "VerticalConstraint", "entities": ["l3"]},
        {"type": "CoincidentConstraint", "entities": ["l0.start", "origin"]},
    ]
    dimensions = [
        {"type": "SketchLinearDimension", "entities": ["l0"], "expression": "wall * 20", "value": 4.0},
        {"type": "SketchLinearDimension", "entities": ["l1"], "expression": "2", "value": 2.0},
    ]
    steps, losses = sketch_steps(2, sketch(curves, constraints=constraints, dimensions=dimensions, name="Live"), PMAP)
    assert losses == []
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch([{"command": "parameters.add", "params": {"name": "wall", "expression": "2 mm"}}])
        results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": "Live"}}])
    finally:
        session.close()
    solved = results[-1]
    assert solved.get("dof") == 0, solved


def first_dimension(steps):
    return next((i for i, s in enumerate(steps) if s["command"] == "sketch.dimension"), len(steps))


POLICE_BUNDLE = r"C:\source\personal\fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle"


@pytest.mark.solidcraft
def test_live_police_sketch_37_builds_without_loss(solidcraft_cli):
    """Sketch 37 of the police bundle has elliptical arcs: it builds with no loss and solves."""
    import json
    import os
    import zipfile

    if not os.path.exists(POLICE_BUNDLE):
        pytest.skip("police bundle not found")
    with zipfile.ZipFile(POLICE_BUNDLE) as bundle:
        record = json.loads(bundle.read("designs/root/sketches/37.json"))
    arcs = [c for c in record["curves"] if c["type"] == "SketchEllipticalArc"]
    assert len(arcs) == 8
    steps, losses = sketch_steps(37, record, PMAP)
    assert [l for l in losses if l.code == "fusion/feature.not-supported"] == []
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch(steps[:first_dimension(steps)] + [{"command": "sketch.solve", "params": {}}])
    finally:
        session.close()
    assert results[-1].get("status", "ok") != "failed"


@pytest.mark.parametrize("excess", [1e-8, -1e-8, 1e-7])
def test_sweep_that_is_two_pi_within_rounding_is_a_full_ellipse(excess):
    record, _ = elliptical_arc(0.0, 2 * math.pi + excess)
    params = arc_step(record)
    assert len(params["points"]) == 9
    assert params["points"][0] == pytest.approx(params["points"][-1], abs=1e-6)


def rectangle(offset_ids=("a", "b", "c")):
    """A 4 x 2 cm rectangle and, for the sides `offset_ids`, a 0.3 cm inner copy of each: an offset of 3 sides."""
    pts = [[0, 0, 0], [4, 0, 0], [4, 2, 0], [0, 2, 0]]
    sides = {n: (pts[i], pts[(i + 1) % 4]) for i, n in enumerate("abcd")}
    inner = {"a": ([0.3, 0.3, 0], [3.7, 0.3, 0]), "b": ([3.7, 0.3, 0], [3.7, 1.7, 0]), "c": ([3.7, 1.7, 0], [0.3, 1.7, 0]),
             "d": ([0.3, 1.7, 0], [0.3, 0.3, 0])}
    curves = [curve(n, "SketchLine", {"start": a, "end": b}) for n, (a, b) in sides.items()]
    curves += [curve("o" + n, "SketchLine", {"start": inner[n][0], "end": inner[n][1]}) for n in offset_ids]
    constraints = [{"type": "Offset", "entities": list(offset_ids) + ["o" + n for n in offset_ids]}]
    dimensions = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    return sketch(curves, constraints=constraints, dimensions=dimensions, name="Open")


def offset_params(steps):
    return [s["params"] for s in steps if s["command"] == "sketch.offset"]


def test_offset_of_an_open_part_of_a_chain_offsets_only_those_curves():
    steps, losses = sketch_steps(2, rectangle(), PMAP)
    assert [o["curves"] for o in offset_params(steps)] == [["f_a", "f_b", "f_c"]]
    assert offset_params(steps)[0]["chain"] is False
    assert losses == []


def test_offset_of_a_closed_loop_keeps_the_default_chain():
    steps, _ = sketch_steps(2, rectangle(("a", "b", "c", "d")), PMAP)
    assert "chain" not in offset_params(steps)[0]


def test_offset_of_two_separate_curves_is_open():
    curves = [curve("a", "SketchLine", {"start": [0, 0, 0], "end": [4, 0, 0]}),
              curve("b", "SketchLine", {"start": [0, 2, 0], "end": [4, 2, 0]}),
              curve("oa", "SketchLine", {"start": [0, 0.3, 0], "end": [4, 0.3, 0]}),
              curve("ob", "SketchLine", {"start": [0, 1.7, 0], "end": [4, 1.7, 0]})]
    record = sketch(curves, constraints=[{"type": "Offset", "entities": ["a", "b", "oa", "ob"]}],
                    dimensions=[{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}])
    steps, _ = sketch_steps(2, record, PMAP)
    assert offset_params(steps)[0]["chain"] is False


def test_offset_of_circles_and_arcs_that_close_is_a_loop():
    half = {"center": [0, 0, 0], "radius": 1.0}
    curves = [curve("c", "SketchCircle", {"center": [5, 0, 0], "radius": 1.0}),
              curve("a1", "SketchArc", dict(half, start=[1, 0, 0], end=[-1, 0, 0])),
              curve("a2", "SketchArc", dict(half, start=[-1, 0, 0], end=[1, 0, 0])),
              curve("oc", "SketchCircle", {"center": [5, 0, 0], "radius": 0.7}),
              curve("oa1", "SketchArc", {"center": [0, 0, 0], "radius": 0.7, "start": [0.7, 0, 0], "end": [-0.7, 0, 0]}),
              curve("oa2", "SketchArc", {"center": [0, 0, 0], "radius": 0.7, "start": [-0.7, 0, 0], "end": [0.7, 0, 0]})]
    record = sketch(curves, constraints=[{"type": "Offset", "entities": ["c", "a1", "a2", "oc", "oa1", "oa2"]}],
                    dimensions=[{"type": "OffsetCurves", "entities": [], "expression": "-3 mm", "value": -0.3}])
    steps, _ = sketch_steps(2, record, PMAP)
    assert offset_params(steps)[0]["curves"][0] == "c1"
    assert "chain" not in offset_params(steps)[0]


def test_offset_pairing_checks_the_spacing_to_the_nearest_parallel_parent():
    """oa lies 3 mm from a but 1 mm from b, so this order pairing of the constraint with the 3 mm dimension is wrong."""
    curves = [curve("a", "SketchLine", {"start": [0, 0, 0], "end": [4, 0, 0]}),
              curve("b", "SketchLine", {"start": [0, 0.4, 0], "end": [4, 0.4, 0]}),
              curve("oa", "SketchLine", {"start": [0, 0.3, 0], "end": [4, 0.3, 0]}),
              curve("ob", "SketchLine", {"start": [0, 0.7, 0], "end": [4, 0.7, 0]})]
    record = sketch(curves, constraints=[{"type": "Offset", "entities": ["a", "b", "oa", "ob"]}],
                    dimensions=[{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}])
    steps, losses = sketch_steps(2, record, PMAP)
    assert "sketch.offset" not in commands(steps)
    assert "no distance dimension" in losses[0].message


def key_of_first_offset(record):
    steps, _ = sketch_steps(2, record, PMAP)
    return offset_key(offset_params(steps)[0])


def test_lost_offset_gives_one_loss_that_names_the_constraint_and_the_dimension():
    steps, losses = sketch_steps(2, rectangle(), PMAP, None, {key_of_first_offset(rectangle())})
    assert "sketch.offset" not in commands(steps) and "sketch.dimension" not in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]
    assert "Offset" in losses[0].message and "a, b, c, oa, ob, oc" in losses[0].message
    assert "OffsetCurves" in losses[0].message and "3 mm" in losses[0].message


def test_trimmed_offset_gives_one_loss_and_keeps_the_reason():
    record = offset_sketch()
    record["curves"][1]["geometry"]["end"] = [1, 0.3, 0]
    steps, losses = sketch_steps(2, record, PMAP)
    assert "sketch.offset" not in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]
    assert "trimmed" in losses[0].message


def test_refusal_reason_goes_into_the_one_loss():
    reasons = {key_of_first_offset(rectangle()): "SolidCraft made 4 curves where Fusion recorded 3"}
    _, losses = sketch_steps(2, rectangle(), PMAP, None, reasons)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]
    assert "made 4 curves" in losses[0].message


def test_offset_counts_name_the_recorded_children():
    offsets = OffsetSteps()
    steps, _, _ = sketch_build(2, rectangle(), PMAP, offsets=offsets)
    assert offsets.counts == {offset_key(offset_params(steps)[0]): 3}


def two_offsets_of_one_line():
    """The line p1 with two offset copies: o1 at 3 mm and o2 at 5 mm."""
    curves = [
        curve("p1", "SketchLine", {"start": [0, 0, 0], "end": [2, 0, 0]}),
        curve("o1", "SketchLine", {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}),
        curve("o2", "SketchLine", {"start": [0, 0.5, 0], "end": [2, 0.5, 0]}),
    ]
    constraints = [{"type": "OffsetConstraint", "entities": ["p1", "o1"]},
                   {"type": "OffsetConstraint", "entities": ["p1", "o2"]}]
    dimensions = [{"type": "SketchOffsetDimension", "entities": ["p1", "o1"], "expression": "3", "value": 0.3},
                  {"type": "SketchOffsetDimension", "entities": ["p1", "o2"], "expression": "5", "value": 0.5}]
    return sketch(curves, constraints=constraints, dimensions=dimensions)


def test_two_offsets_of_the_same_curves_have_their_own_keys():
    offsets = OffsetSteps()
    steps, _, _ = sketch_build(2, two_offsets_of_one_line(), PMAP, offsets=offsets)
    first, second = offset_params(steps)
    assert offsets.counts == {offset_key(first): 1, offset_key(second): 1}
    refused_steps, losses = sketch_steps(2, two_offsets_of_one_line(), PMAP, None, {offset_key(first)})
    assert offset_params(refused_steps) == [second]
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


@pytest.mark.solidcraft
def test_live_offset_of_three_sides_of_a_rectangle_makes_exactly_three_curves(solidcraft_cli):
    steps, losses = sketch_steps(2, rectangle(), PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch(steps)
    finally:
        session.close()
    made = [r for s, r in zip(steps, results) if s["command"] == "sketch.offset"][0]
    assert len(made["created"]["curves"]) == 3
    assert losses == []
