import pytest

from fusion2solidcraft.sketches import sketch_build, sketch_steps
from sketch_records import PMAP, commands, curve, nurbs, sketch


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


def test_numeric_expression_without_names_uses_the_value():
    dims = [{"type": "Linear", "entities": ["l1"], "expression": "5+5", "value": 1.0}]
    steps, _ = sketch_steps(2, sketch(two_lines(), dimensions=dims), PMAP)
    assert steps[-2]["params"]["value"] == "10.0 mm"


@pytest.mark.parametrize("entities", [[], ["gone"]])
def test_dimension_without_a_sketch_entity_is_dropped_with_a_loss(entities):
    dims = [{"type": "SketchLinearDimension", "entities": entities, "expression": "1", "value": 0.1}]
    steps, losses = sketch_steps(2, sketch(two_lines(), dimensions=dims), PMAP)
    assert "sketch.dimension" not in commands(steps)
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]
