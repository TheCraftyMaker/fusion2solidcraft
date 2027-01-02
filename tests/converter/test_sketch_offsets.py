from fusion2solidcraft.sketch_offsets import OffsetSteps
from fusion2solidcraft.sketch_state import SketchSteps
from fusion2solidcraft.sketches import SketchBuild, sketch_build, sketch_steps
from sketch_records import PMAP, commands, curve, loop_offset_sketch, offset_params, offset_sketch, rectangle, sketch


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


def test_offset_without_distance_draws_the_curve_and_drops_the_constraint():
    steps, losses = sketch_steps(2, offset_sketch(with_dimension=False), PMAP)
    assert "sketch.offset" not in commands(steps)
    assert commands(steps).count("sketch.line") == 3
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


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
    assert losses == []


def test_a_constraint_on_a_chain_offset_child_waits_for_the_id_of_the_curve():
    made = SketchBuild(2, loop_offset_sketch([]), PMAP, None, OffsetSteps())
    made.build()
    assert "sketch.constraint.horizontal" not in commands(made.out.steps) and "oa" in made.ids.pending
    late = SketchSteps(2)
    made.ids.found("oa", "l9", {})
    made.mapper.map_late(late)
    assert late.steps == [{"command": "sketch.constraint.horizontal", "params": {"line": "l9"}}] and late.losses == []


def test_a_constraint_on_a_chain_offset_child_that_is_not_found_is_a_loss():
    made = SketchBuild(2, loop_offset_sketch([]), PMAP, None, OffsetSteps())
    made.build()
    late = SketchSteps(2)
    made.mapper.map_late(late)
    assert late.steps == [] and [l.code for l in late.losses] == ["fusion/sketch.constraint-dropped"]
    assert "oa" in late.losses[0].message


def test_single_curve_offset_registers_child_id():
    steps, losses = sketch_steps(2, offset_sketch(), PMAP)
    assert losses == [] and steps[4]["params"] == {"line": "l1"}


def test_curve_map_has_the_single_offset_child_and_not_the_loop_children():
    _, _, ids = sketch_build(2, offset_sketch(), PMAP)
    assert ids == {"p1": "f_p1", "o1": "l1", "l9": "f_l9"}
    _, _, loop = sketch_build(2, loop_offset_sketch([]), PMAP)
    assert loop == {"a": "f_a", "b": "f_b", "c": "f_c", "d": "f_d"}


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
