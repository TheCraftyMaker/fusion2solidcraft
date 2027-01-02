"""What a sketch does without when SolidCraft refuses a step."""
import pytest

from convert_support import fake
from fusion2solidcraft.sketch_late import LATE_GUARD
from fusion2solidcraft.sketch_refusals import MAX_DROPPED
from refusal_support import convert, named, refusing
from sketch_fixtures import fixture_sketch
from sketch_records import curve, sketch

SQUARE = [[0, 0, 0], [1, 0, 0], [1, 1, 0]]
LINES = [curve("a", "SketchLine", {"start": SQUARE[0], "end": SQUARE[1]}),
         curve("b", "SketchLine", {"start": SQUARE[1], "end": SQUARE[2]})]


def test_a_dimension_that_the_sketch_already_determines_stays_as_driven(make_bundle):
    record = sketch(LINES, dimensions=[{"type": "Linear", "entities": ["a.start", "a.end"], "expression": "10 mm", "value": 1,
                                        "orientation": "aligned"}])
    session = refusing("already determined by other constraints; add it as a driven dimension",
                       lambda s: s["command"] == "sketch.dimension" and "value" in s["params"])
    losses, steps = convert(make_bundle, record, session)
    assert named(steps, "sketch.dimension") == [
        {"entities": ["f_a.start", "f_a.end"], "driven": True, "orientation": "aligned"}]
    assert len(losses) == 1 and "already determined" in losses[0]


def test_a_refused_curvature_constraint_becomes_tangent(make_bundle):
    record = sketch(LINES, constraints=[{"type": "Smooth", "entities": ["a", "b"]}])
    losses, steps = convert(make_bundle, record, refusing("no", lambda s: s["command"] == "sketch.constraint.curvature"))
    assert named(steps, "sketch.constraint.tangent") == [{"a": "f_a", "b": "f_b"}] and len(losses) == 1


def test_a_distance_between_lines_that_are_not_quite_parallel_starts_at_a_point(make_bundle):
    record = sketch(LINES, dimensions=[{"type": "Offset", "entities": ["a", "b"], "expression": "10 mm", "value": 1}])
    session = refusing("value: expected an angle, got a length",
                       lambda s: s["command"] == "sketch.dimension" and s["params"]["entities"][0] == "f_a")
    losses, steps = convert(make_bundle, record, session)
    assert named(steps, "sketch.dimension")[0]["entities"] == ["f_a.start", "f_b"] and losses == []


def test_several_refused_constraints_are_left_out(make_bundle):
    record = sketch(LINES, constraints=[{"type": "Horizontal", "entities": ["a"]}, {"type": "Vertical", "entities": ["b"]},
                                        {"type": "Perpendicular", "entities": ["a", "b"]}])
    session = refusing("no", lambda s: s["command"] in ("sketch.constraint.horizontal", "sketch.constraint.vertical"))
    losses, steps = convert(make_bundle, record, session)
    assert len(losses) == 2 and len(named(steps, "sketch.constraint.perpendicular")) == 1


def test_a_sketch_that_only_builds_with_its_ends_apart(make_bundle):
    session = refusing("no", lambda s: s["command"] == "sketch.line" and any(isinstance(p, str) for p in s["params"]["points"]))
    losses, steps = convert(make_bundle, sketch(LINES), session)
    assert [p["points"][0] for p in named(steps, "sketch.line")] == [[0.0, 0.0], [10.0, 0.0]]
    assert len(losses) == 1 and "separate points" in losses[0]


def test_too_many_refused_constraints_build_the_sketch_with_its_ends_apart(make_bundle):
    names = [f"z{n}" for n in range(MAX_DROPPED + 1)]
    zigzag = [curve(name, "SketchLine", {"start": [n, n % 2, 0], "end": [n + 1, (n + 1) % 2, 0]}) for n, name in enumerate(names)]
    record = sketch(zigzag, constraints=[{"type": "Horizontal", "entities": [name]} for name in names])
    joined = []

    def refuses(step):
        if step["command"] == "sketch.line" and any(isinstance(p, str) for p in step["params"]["points"]):
            joined.append(True)
        elif step["command"] == "sketch.create":
            joined.clear()
        return step["command"] == "sketch.constraint.horizontal" and bool(joined)

    losses, steps = convert(make_bundle, record, refusing("no", refuses))
    assert len(named(steps, "sketch.constraint.horizontal")) == MAX_DROPPED + 1
    assert len(losses) == 1 and "separate points" in losses[0]


def test_a_pattern_whose_copies_are_not_where_fusion_has_them_is_drawn_as_recorded(make_bundle):
    record, _ = fixture_sketch("sketch_patterns", 2)
    session = fake()
    losses, steps = convert(make_bundle, record, session)
    assert named(steps, "sketch.pattern.circular") == []
    assert len(named(steps, "sketch.circle.center")) == sum(c["type"] == "SketchCircle" for c in record["curves"])
    assert len(losses) == 2 and all("other places" in m for m in losses)
    assert LATE_GUARD in [c[1] for c in session.calls("restore")] and session._snapshots == {}


@pytest.mark.parametrize("key", ["n", "w"])
def test_a_refused_curve_in_space_leaves_the_other_curves(make_bundle, key):
    record, _ = fixture_sketch("sketch_3d", 0)
    command = {"n": "sketch.line3d", "w": "sketch.spline3d"}[key]
    losses, steps = convert(make_bundle, record, refusing("no", lambda s: s["command"] == command))
    assert named(steps, command) == [] and len(named(steps, "sketch.circle.center")) == 1
    assert any(f"SolidCraft refused {command}: no" in m for m in losses)


def test_a_refused_pattern_leaves_no_checkpoint(make_bundle):
    record, _ = fixture_sketch("sketch_patterns", 2)
    session = refusing("no", lambda s: s["command"] == "sketch.pattern.circular")
    losses, steps = convert(make_bundle, record, session)
    assert named(steps, "sketch.pattern.circular") == [] and len(losses) == 2
    assert session._snapshots == {}


def test_a_determined_dimension_with_a_plain_number_gives_one_loss(make_bundle):
    record = sketch(LINES, dimensions=[{"type": "Linear", "entities": ["a.start", "a.end"], "expression": "10", "value": 1,
                                        "orientation": "aligned"}])
    session = refusing("already determined by other constraints", lambda s: s["command"] == "sketch.dimension" and "value" in s["params"])
    losses, steps = convert(make_bundle, record, session)
    assert named(steps, "sketch.dimension")[0]["driven"] is True and len(losses) == 1
