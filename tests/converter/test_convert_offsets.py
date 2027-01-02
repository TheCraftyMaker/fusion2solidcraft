import pytest

from fusion2solidcraft.offset_check import SKETCH_GUARD
from fusion2solidcraft.report import (
    FEATURE_NOT_SUPPORTED,
    SKETCH_CONSTRAINT_DROPPED,
)
from fusion2solidcraft.session import StepFailed
from scshapes import box_cm
from scbundles import extrude_feature, rect_sketch, timeline_item
from convert_support import PLATE, fake, run


def test_offset_that_solidcraft_refuses_keeps_the_sketch(make_bundle):
    """The sketch is built again with the offset curves drawn as they are, so the extrude that uses it still converts."""
    session = fake()
    session.fail["sketch.offset"] = lambda params: True
    sketch = rect_sketch(0)
    sketch["curves"].append({"id": "o0", "type": "SketchLine", "construction": False, "reference": False,
                             "geometry": {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}, "projected_from": None})
    sketch["constraints"] = [{"type": "Offset", "entities": ["l0", "o0"]}]
    sketch["dimensions"] = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    assert [i["status"] for i in report.items] == ["sketch", "converted"]
    assert [loss.code for loss in report.items[0]["losses"]] == [SKETCH_CONSTRAINT_DROPPED]
    assert [s["command"] for s in session.calls("batch")[-2][1]].count("sketch.offset") == 0
    assert ("restore", SKETCH_GUARD) in session.log and ("forget", SKETCH_GUARD) not in session.log


def three_side_offset_bundle(make_bundle):
    """Sketch 0: a rectangle whose sides l0, l1 and l2 have an inner copy (o0, o1, o2), as Fusion records an offset of
    3 sides. Extrude 1 uses it."""
    sketch = rect_sketch(0)
    inner = [[[0, 0.3, 0], [1.7, 0.3, 0]], [[1.7, 0.3, 0], [1.7, 0.7, 0]], [[1.7, 0.7, 0], [0, 0.7, 0]]]
    for i, (a, b) in enumerate(inner):
        sketch["curves"].append({"id": "o%d" % i, "type": "SketchLine", "construction": False, "reference": False,
                                 "geometry": {"start": a, "end": b}, "projected_from": None})
    sketch["constraints"] = [{"type": "Offset", "entities": ["l0", "l1", "l2", "o0", "o1", "o2"]}]
    sketch["dimensions"] = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})


def offset_made(curves):
    return lambda session, params: {"created": {"curves": curves}}


def test_offset_that_makes_other_curves_than_fusion_recorded_is_drawn_as_recorded(make_bundle):
    """Fusion has 3 offset curves and SolidCraft made 4: the sketch is built again without the offset."""
    session = fake()
    session.effects["sketch.offset"] = offset_made(["l1", "l2", "l3", "l4"])
    report, _ = run(three_side_offset_bundle(make_bundle), session)
    assert [i["status"] for i in report.items] == ["sketch", "converted"]
    losses = report.items[0]["losses"]
    assert [l.code for l in losses] == [SKETCH_CONSTRAINT_DROPPED]
    assert "made 4 curves" in losses[0].message and "recorded 3" in losses[0].message
    batches = [[s["command"] for s in steps] for _, steps in session.calls("batch")]
    sketch_batches = [b for b in batches if "sketch.create" in b]
    assert [b.count("sketch.offset") for b in sketch_batches] == [1, 0]
    assert session._snapshots == {}


def test_offset_that_makes_the_recorded_number_of_curves_is_kept(make_bundle):
    session = fake()
    session.effects["sketch.offset"] = offset_made(["l1", "l2", "l3"])
    report, _ = run(three_side_offset_bundle(make_bundle), session)
    assert report.items[0]["losses"] == []
    assert sum("sketch.offset" in [s["command"] for s in steps] for _, steps in session.calls("batch")) == 1
    assert session._snapshots == {}


def _sketch_build_fails_on_retry(monkeypatch):
    from fusion2solidcraft import sketch_run as convert_module

    calls = []

    class Build(convert_module.SketchBuild):
        def __init__(self, *args, **kwargs):
            calls.append(1)
            if len(calls) > 1:
                raise RuntimeError("broken retry")
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(convert_module, "SketchBuild", Build)


@pytest.mark.parametrize("retry", ["wrong-count", "refused-offset", "rename"])
def test_a_failed_retry_build_loses_only_the_sketch(make_bundle, monkeypatch, retry):
    session = fake()
    if retry == "wrong-count":
        session.effects["sketch.offset"] = offset_made(["l1", "l2", "l3", "l4"])
    elif retry == "refused-offset":
        session.fail["sketch.offset"] = lambda params: True
    else:
        session.fail["sketch.create"] = lambda params: StepFailed(0, "another feature is called `Sketch1`")
    _sketch_build_fails_on_retry(monkeypatch)
    report, _ = run(three_side_offset_bundle(make_bundle), session)
    assert report.items[0]["status"] == "sketch"
    assert report.items[0]["losses"][-1].code == FEATURE_NOT_SUPPORTED
    assert "broken retry" in report.items[0]["losses"][-1].message
    assert report.items[1]["status"] == "fallback"


def test_sketch_without_offset_makes_no_checkpoint(make_bundle):
    session = fake()
    run(make_bundle([timeline_item(0, "Sketch1", "Sketch")], sketches={0: rect_sketch(0)}), session)
    assert SKETCH_GUARD not in [c[1] for c in session.calls("checkpoint")]
