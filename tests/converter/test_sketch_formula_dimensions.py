import math

import pytest

from convert_support import PLATE, fake, run
from fusion2solidcraft.report import SKETCH_CONSTRAINT_DROPPED
from fusion2solidcraft.sketches import sketch_steps
from scbundles import extrude_feature, rect_sketch, timeline_item
from scshapes import box_cm
from sketch_records import PMAP, curve, sketch

LINE = curve("l1", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]})


def dimension_values(dim):
    steps, losses = sketch_steps(2, sketch([LINE], dimensions=[dim]), PMAP)
    return [s["params"]["value"] for s in steps if s["command"] == "sketch.dimension"], losses


@pytest.mark.parametrize(
    "expression, value, kind, expected",
    [
        ("5+5", 1.0, "Linear", "(5+5) mm"),
        ("5+5", 10.0, "Linear", "(5+5) cm"),
        ("2*5", 25.4, "Linear", "(2*5) in"),
        ("90/2", math.pi / 4, "Angular", "(90/2) deg"),
        ("wall * 2 + 1 mm", 0.5, "Linear", "wall * 2 + 1 mm"),
        ("-wall - 0.2 mm", -0.4, "Offset", "-wall - 0.2 mm"),
    ],
)
def test_formula_dimension_is_sent_as_an_expression(expression, value, kind, expected):
    values, losses = dimension_values({"type": kind, "entities": ["l1"], "expression": expression, "value": value})
    assert values == [expected]
    assert losses == []


def test_formula_with_a_unit_that_no_unit_explains_keeps_the_value():
    values, _ = dimension_values({"type": "Linear", "entities": ["l1"], "expression": "5+5", "value": 0.7})
    assert values == ["7.0 mm"]


def test_formula_dimension_without_a_value_and_a_unit_is_a_loss():
    values, losses = dimension_values({"type": "Linear", "entities": ["l1"], "expression": "5+5"})
    assert values == [] and [loss.code for loss in losses] == [SKETCH_CONSTRAINT_DROPPED]


def test_refused_formula_is_built_again_with_its_value_and_one_loss(make_bundle):
    session = fake()
    sketch_record = rect_sketch(0)
    sketch_record["dimensions"] = [{"type": "Linear", "entities": ["l0"], "expression": "5+5", "value": 1.0}]
    session.fail["sketch.dimension"] = lambda params: params["value"] == "(5+5) mm"
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch_record},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    values = [s["params"]["value"] for s in session.calls("batch")[-2][1] if s["command"] == "sketch.dimension"]
    assert values == ["10.0 mm"]
    losses = report.items[0]["losses"]
    assert [loss.code for loss in losses] == [SKETCH_CONSTRAINT_DROPPED]
    assert "(5+5) mm" in losses[0].message and "10.0 mm" in losses[0].message
    assert report.items[1]["status"] == "converted"


def test_refused_dimension_that_is_not_a_formula_is_dropped_as_before(make_bundle):
    session = fake()
    sketch_record = rect_sketch(0)
    sketch_record["dimensions"] = [{"type": "Linear", "entities": ["l0"], "expression": "20 mm", "value": 2.0}]
    session.fail["sketch.dimension"] = lambda params: True
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch_record},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    assert len(session.calls("batch")) == 3
    assert [loss.code for loss in report.items[0]["losses"]] == [SKETCH_CONSTRAINT_DROPPED]


def _formula_bundle(make_bundle, dimension):
    sketch_record = rect_sketch(0)
    sketch_record["dimensions"] = [dimension]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch_record},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})


def test_refused_angle_formula_is_built_again_with_its_value(make_bundle):
    session = fake()
    path = _formula_bundle(make_bundle, {"type": "Angular", "entities": ["l0", "l1"], "expression": "90/2",
                                         "value": math.pi / 4})
    session.fail["sketch.dimension"] = lambda params: "(90/2)" in str(params["value"])
    report, _ = run(path, session)
    sent = [s["params"]["value"] for b in session.calls("batch") for s in b[1] if s["command"] == "sketch.dimension"]
    assert sent == ["(90/2) deg", "45.0 deg"]
    assert [loss.code for loss in report.items[0]["losses"]] == [SKETCH_CONSTRAINT_DROPPED]


def test_formula_whose_recorded_value_is_refused_too_is_dropped(make_bundle):
    session = fake()
    path = _formula_bundle(make_bundle, {"type": "Linear", "entities": ["l0"], "expression": "5+5", "value": 1.0})
    session.fail["sketch.dimension"] = lambda params: True
    report, _ = run(path, session)
    sent = [s["params"]["value"] for b in session.calls("batch") for s in b[1] if s["command"] == "sketch.dimension"]
    assert sent == ["(5+5) mm", "10.0 mm"]
    assert len(report.items[0]["losses"]) == 2


def test_offset_distance_of_a_numbers_only_formula_uses_the_recorded_value():
    from sketch_records import offset_sketch
    record = offset_sketch()
    record["dimensions"][0].update(expression="1+2", value=0.3)
    steps, _ = sketch_steps(2, record, PMAP)
    distances = [s["params"]["distance"] for s in steps if s["command"] == "sketch.offset"]
    assert distances and all("(" not in str(d) for d in distances)
