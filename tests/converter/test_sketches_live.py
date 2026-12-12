import pytest

from fusion2solidcraft.launch import open_session
from fusion2solidcraft.sketches import sketch_steps
from sketch_records import PMAP, commands, curve, loop_offset_sketch, nurbs, rectangle, sketch, two_loops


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


def _regions(session, steps, name):
    results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": name}},
                                     {"command": "sketch.inspect", "params": {"sketch": name}}])
    return [p["area_mm2"] for p in results[-1]["profiles"]]


def _has_area(areas, want):
    return any(abs(a - want) <= 1e-3 * want for a in areas)


@pytest.mark.solidcraft
def test_live_offset_whose_end_fusion_moved_keeps_the_inner_region(solidcraft_cli):
    from test_sketch_regions import moved_end_sketch

    steps, _ = sketch_steps(2, moved_end_sketch(), PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        areas = _regions(session, steps, "Moved")
    finally:
        session.close()
    assert _has_area(areas, 378.0), areas  # the 27 x 14 mm region inside oa, ob, oc and the wall


@pytest.mark.solidcraft
@pytest.mark.parametrize("index, area_mm2", [(106, 9.63374), (116, 8.4995), (197, 0.714976), (230, 3.0182)])
def test_live_police_sketch_has_the_fusion_profile_area(solidcraft_cli, index, area_mm2):
    """Sketch 106 has an offset whose end Fusion moved. Sketches 116, 197 and 230 repeat projected curves."""
    import json
    import os
    import zipfile

    if not os.path.exists(POLICE_BUNDLE):
        pytest.skip("police bundle not found")
    with zipfile.ZipFile(POLICE_BUNDLE) as bundle:
        record = json.loads(bundle.read(f"designs/root/sketches/{index}.json"))
    steps, _ = sketch_steps(index, record, PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        areas = _regions(session, steps, record["name"])
    finally:
        session.close()
    assert _has_area(areas, area_mm2), sorted(areas)
