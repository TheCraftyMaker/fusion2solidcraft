from fusion2solidcraft.sketch_offsets import OffsetSteps
from fusion2solidcraft.sketch_offsets import offset_key
from fusion2solidcraft.sketches import sketch_build, sketch_steps
from sketch_records import PMAP, commands, curve, offset_params, offset_sketch, rectangle, sketch


def test_refused_offset_draws_the_curves_and_drops_the_constraint():
    steps, losses = sketch_steps(2, offset_sketch(), PMAP, None, {key_of_first_offset(offset_sketch())})
    assert "sketch.offset" not in commands(steps)
    assert commands(steps).count("sketch.line") == 3
    assert [l.code for l in losses] == ["fusion/sketch.constraint-dropped"]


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
