from fusion2solidcraft.sketches import sketch_steps
from sketch_records import PMAP, commands, curve, sketch, two_loops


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
