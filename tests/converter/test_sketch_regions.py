"""Sketch builds whose regions must keep the areas of the Fusion profiles: an offset end that Fusion moved, and the
duplicate curves that a face projection records."""

import math

from fusion2solidcraft.sketch_geometry import same_curve
from fusion2solidcraft.sketches import sketch_build, sketch_steps
from sketch_records import PMAP, commands, curve, nurbs, sketch


def line(cid, a, b, **extra):
    return curve(cid, "SketchLine", {"start": a + [0], "end": b + [0]}, **extra)


def moved_end_sketch(end_x=1.0):
    """An outer loop, a wall line at x = 1 and the offset of the open chain a, b, c by 0.3 cm to the inside. Fusion ends
    the offset curve oc at the wall (x = 1); the plain offset of c ends at x = 1.2."""
    curves = [
        line("a", [1, 2], [4, 2]), line("b", [4, 2], [4, 0]), line("c", [4, 0], [1.2, 0]),
        line("e", [1.2, 0], [0, 0]), line("f", [0, 0], [0, 2]), line("g", [0, 2], [1, 2]),
        line("w", [1, 1.7], [1, 0.3]),
        line("oa", [1, 1.7], [3.7, 1.7]), line("ob", [3.7, 1.7], [3.7, 0.3]), line("oc", [3.7, 0.3], [end_x, 0.3]),
    ]
    constraints = [{"type": "Offset", "entities": ["a", "b", "c", "oa", "ob", "oc"]}]
    dimensions = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    return sketch(curves, constraints=constraints, dimensions=dimensions, name="Moved")


def test_offset_whose_end_fusion_moved_is_drawn_as_recorded():
    steps, losses = sketch_steps(2, moved_end_sketch(), PMAP)
    assert "sketch.offset" not in commands(steps)
    assert commands(steps).count("sketch.line") == 10
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]
    assert "Fusion moved an end of the offset curves" in losses[0].message


def test_offset_with_plain_ends_is_still_an_offset():
    steps, losses = sketch_steps(2, moved_end_sketch(end_x=1.2), PMAP)
    assert commands(steps).count("sketch.offset") == 1
    assert losses == []


def test_offset_end_that_meets_no_curve_is_still_an_offset():
    """Fusion shortened oc, but its end touches nothing, so no region needs it there."""
    steps, losses = sketch_steps(2, moved_end_sketch(end_x=1.5), PMAP)
    assert commands(steps).count("sketch.offset") == 1
    assert losses == []


def fixed(cid, a, b, **extra):
    return line(cid, a, b, reference=True, **extra)


def test_duplicate_fixed_curves_are_drawn_once():
    curves = [fixed("a", [0, 0], [2, 0]), fixed("b", [0, 0], [2, 0]), fixed("r", [2, 0], [0, 0]),
              fixed("c", [0, 1], [2, 1])]
    steps, losses, ids = sketch_build(2, sketch(curves), PMAP)
    assert losses == []
    assert commands(steps).count("sketch.line") == 2
    assert ids == {"a": "f_a", "b": "f_a", "r": "f_a", "c": "f_c"}


def test_projected_face_curve_that_repeats_a_fixed_curve_is_drawn_once():
    source = {"kind": "face", "point": [1, 0, 0], "body": None}
    curves = [fixed("a", [0, 0], [2, 0]), line("b", [2, 0], [0, 0], projected_from=source)]
    steps, _, ids = sketch_build(2, sketch(curves), PMAP)
    assert commands(steps).count("sketch.line") == 1 and ids["b"] == "f_a"


def test_curves_that_are_not_duplicates_are_all_drawn():
    curves = [
        fixed("a", [0, 0], [2, 0]),
        line("free", [0, 0], [2, 0]),  # not fixed: the solver may move it
        fixed("cons", [0, 0], [2, 0], construction=True),
        fixed("apart", [0, 0], [2, 0.001]),  # 0.01 mm off at one end
        fixed("tied", [0, 0], [2, 0]),
    ]
    record = sketch(curves, constraints=[{"type": "Coincident", "entities": ["tied.start", "free.start"]}])
    steps, _ = sketch_steps(2, record, PMAP)
    assert commands(steps).count("sketch.line") == 5


def test_duplicate_spline_with_other_control_points_is_drawn_once():
    quad = [[0, 0, 0], [1, 2, 0], [2, 0, 0]]
    cubic = [quad[0], [2 / 3, 4 / 3, 0], [4 / 3, 4 / 3, 0], quad[2]]  # the same curve, degree raised to 3
    curves = [curve("q", "SketchFixedSpline", nurbs(quad, 2), reference=True),
              curve("k", "SketchFixedSpline", nurbs(cubic[::-1], 3), reference=True)]
    steps, _ = sketch_steps(2, sketch(curves), PMAP)
    assert commands(steps).count("sketch.spline.control_knots") == 1


def test_same_curve_compares_the_shape():
    arc = {"center": [0, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0], "normal": [0, 0, 1]}
    other_way = dict(arc, normal=[0, 0, -1])  # the three-quarter arc between the same ends
    assert same_curve(curve("a", "SketchArc", arc), curve("b", "SketchArc", dict(arc)))
    assert not same_curve(curve("a", "SketchArc", arc), curve("b", "SketchArc", other_way))
    ellipse = {"center": [0, 0, 0], "major_axis": [1, 0, 0], "major_radius": 2.0, "minor_radius": 1.0,
               "start_angle": 0.0, "end_angle": 1.5, "start": [2.0, 0, 0], "end": [2 * math.cos(1.5), math.sin(1.5), 0]}
    assert same_curve(curve("e", "SketchEllipticalArc", ellipse), curve("f", "SketchEllipticalArc", dict(ellipse)))
    assert not same_curve(curve("e", "SketchEllipticalArc", ellipse),
                          curve("f", "SketchEllipticalArc", dict(ellipse, minor_radius=1.01)))
    circle = {"center": [0, 0, 0], "radius": 1.0}
    assert same_curve(curve("c", "SketchCircle", circle), curve("d", "SketchCircle", dict(circle)))
    assert not same_curve(curve("c", "SketchCircle", circle), curve("d", "SketchCircle", dict(circle, radius=1.1)))
