from fusion2solidcraft.report import (
    FEATURE_NOT_SUPPORTED,
)
from fusion2solidcraft.session import StepFailed
from scshapes import box_cm
from scbundles import extrude_feature, rect_sketch, timeline_item
from convert_support import PLATE, fake, run, sketch_names


def split_arc_bundle(make_bundle, sketch_name="Sketch1"):
    """Sketch 0 (a rectangle), Extrude1, Sketch 2 with an arc c9, and a split of Body1 by that arc."""
    arc = {"id": "c9", "type": "SketchArc", "construction": False, "reference": False, "projected_from": None,
           "geometry": {"center": [1, 0, 0], "normal": [0, 0, 1], "reference_vector": [1, 0, 0], "radius": 1.0,
                        "start_angle": 0.0, "end_angle": 1.0, "start": [2, 0, 0], "end": [1.5, 0.8, 0]}}
    sketch = rect_sketch(2, name=sketch_name)
    sketch["curves"].append(arc)
    split = {"index": 3, "name": "Split1", "type": "SplitBody", "properties": {"is_splitting_tool_extended": True},
             "picks": [{"kind": "body", "token": "t1", "name": "Body1", "component": "Body", "role": "bodies"},
                       {"kind": "sketch_curve", "sketch_index": 2, "curve_id": "c9", "point": [1.5, 0.8, 0], "role": "tool"}]}
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, sketch_name, "Sketch"), timeline_item(3, "Split1", "SplitBody")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1"), 3: split},
                       sketches={0: rect_sketch(0), 2: sketch}, results={1: [box_cm("t1", "Body1", PLATE)]},
                       steps={1: b"STEP-1", 3: b"STEP-1"})


def split_steps(session):
    return [s for _, steps in session.calls("batch") for s in steps if s["command"] == "solid.split_body"]


def test_split_by_arc_sends_the_feature_id_of_its_sketch(make_bundle):
    """Sketch 0 gets feature id 4 and sketch 2 feature id 9: the split names sketch 2 by its integer id."""
    session = fake()
    ids = iter([4, 9])
    session.effects["sketch.create"] = lambda s, params: {"sketch": next(ids)}
    report, _ = run(split_arc_bundle(make_bundle), session)
    (step,) = split_steps(session)
    assert step["params"]["sketch"] == 9 and step["params"]["line"] == "f_c9"
    assert report.items[3]["status"] == "converted", report.items[3]


def test_split_by_arc_uses_the_sketch_after_a_rename_retry(make_bundle):
    """SolidCraft refuses the first name of sketch 2, so it is built again under `Sketch2 (2)`: the split names that build."""
    session = fake()
    refused = []

    def clash(params):
        if params["name"] == "Sketch2" and not refused:
            refused.append(params["name"])
            return StepFailed(0, "another feature is called `Sketch2`")

    session.fail["sketch.create"] = clash
    ids = iter([4, 9])
    session.effects["sketch.create"] = lambda s, params: {"sketch": next(ids)}
    run(split_arc_bundle(make_bundle, "Sketch2"), session)
    assert refused and sketch_names(session) == ["Sketch1", "Sketch2", "Sketch2 (2)"]
    (step,) = split_steps(session)
    assert step["params"]["sketch"] == 9


def test_split_by_arc_of_a_sketch_that_did_not_build_falls_back(make_bundle):
    session = fake()
    session.fail["sketch.arc.center_point"] = lambda params: True
    report, _ = run(split_arc_bundle(make_bundle), session)
    assert report.items[2]["status"] == "sketch" and report.items[2]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert report.items[3]["status"] == "fallback" and split_steps(session) == []
