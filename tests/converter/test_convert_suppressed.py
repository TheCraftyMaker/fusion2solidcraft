"""A suppressed Fusion item is built in SolidCraft and then suppressed there, with nothing checked against Fusion."""

import pytest

from fusion2solidcraft.report import FALLBACK, FEATURE_NOT_SUPPORTED, SKETCH, SUPPRESSED
from scbundles import Extent, extrude_feature, rect_sketch, timeline_item
from scshapes import box_cm, box_mm
from convert_support import PLATE, fake, run

SKETCH_ID, FEATURE_ID = 41, 42


def with_ids(session):
    """The fake gives each sketch and each extrude a feature id, and `timeline.suppress` puts a join back to its old shape."""
    plain = session.effects["solid.extrude"]

    def extrude(session, params):
        return dict(plain(session, params), feature=FEATURE_ID)

    def suppress(session, params):
        if "Body1" in session.bodies:
            session.bodies["Body1"] = box_mm(PLATE)
        return {"features": params["features"], "suppressed": True}

    session.effects["solid.extrude"] = extrude
    session.effects["sketch.create"] = lambda session, params: {"sketch": SKETCH_ID, "name": params["name"]}
    session.effects["timeline.suppress"] = suppress
    return session


def suppress_second(make_bundle):
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Extrude2", "Extrude", suppressed=True)]
    features = {1: extrude_feature(1, "Extrude1"),
                2: extrude_feature(2, "Extrude2", "Join", extent=Extent(one=("3 mm", 0.3)))}
    results = {1: [box_cm("t1", "Body1", PLATE)]}
    return make_bundle(timeline, features=features, sketches={0: rect_sketch(0)}, results=results,
                       steps={1: b"STEP-1"})


def suppress_calls(session):
    return [step for _, steps in session.calls("batch") for step in steps if step["command"] == "timeline.suppress"]


def test_suppressed_join_is_built_and_suppressed(make_bundle):
    session = with_ids(fake())
    report, _ = run(suppress_second(make_bundle), session)
    item = report.items[2]
    assert item["status"] == SUPPRESSED
    assert item["losses"] == []
    assert suppress_calls(session)[0]["params"] == {"features": [FEATURE_ID], "suppressed": True}
    extrudes = [s for _, steps in session.calls("batch") for s in steps if s["command"] == "solid.extrude"]
    assert [s["params"]["name"] for s in extrudes] == ["Extrude1", "Extrude2"]
    assert session.bodies["Body1"]["volume_mm3"] == pytest.approx(PLATE.x1 * PLATE.y1 * PLATE.z1)
    assert ("restore", "item-2") not in session.log


def test_suppressed_item_is_not_measured(make_bundle):
    session = with_ids(fake())
    run(suppress_second(make_bundle), session)
    measured = [c for c in session.calls("measure") if c[1] and "Body1" in c[1]]
    assert len(measured) == 1  # only the check of Extrude1


def test_suppressed_new_body_extrude_needs_its_result_bodies(make_bundle):
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude", suppressed=True)]
    bundle = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0)})
    session = with_ids(fake())
    report, _ = run(bundle, session)
    item = report.items[1]
    assert item["status"] == FALLBACK
    assert item["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert "suppressed" in item["losses"][0].message and "result bodies" in item["losses"][0].message
    assert suppress_calls(session) == []
    assert "Body1" not in session.bodies


def test_suppressed_feature_without_mapper_changes_nothing(make_bundle):
    timeline = [timeline_item(0, "Mystery1", "Mystery", suppressed=True)]
    features = {0: {"index": 0, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": []}}
    session = fake()
    report, _ = run(make_bundle(timeline, features=features), session)
    assert report.items[0]["status"] == FALLBACK
    assert session.calls("batch") == []
    assert session.calls("checkpoint") == [("checkpoint", "final-compare")]


def test_refused_step_goes_back_to_before_the_item(make_bundle):
    session = with_ids(fake())
    session.fail["timeline.suppress"] = lambda params: True
    report, _ = run(suppress_second(make_bundle), session)
    assert report.items[2]["status"] == FALLBACK
    assert report.items[2]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert ("restore", "item-2") in session.log
    assert session.bodies["Body1"]["volume_mm3"] == pytest.approx(PLATE.x1 * PLATE.y1 * PLATE.z1)


def test_feature_without_an_id_is_not_suppressed_blind(make_bundle):
    session = fake()  # the fake extrude result has no "feature" id
    report, _ = run(suppress_second(make_bundle), session)
    assert report.items[2]["status"] == FALLBACK
    assert "feature id" in report.items[2]["losses"][0].message
    assert suppress_calls(session) == []
    assert ("restore", "item-2") in session.log


def test_suppressed_sketch_is_built_and_suppressed(make_bundle):
    timeline = [timeline_item(0, "Sketch1", "Sketch", suppressed=True)]
    session = with_ids(fake())
    report, _ = run(make_bundle(timeline, sketches={0: rect_sketch(0)}), session)
    assert report.items[0]["status"] == SUPPRESSED
    assert suppress_calls(session)[0]["params"] == {"features": [SKETCH_ID], "suppressed": True}


def test_suppressed_sketch_that_does_not_build_stays_a_sketch_loss(make_bundle):
    timeline = [timeline_item(0, "Sketch1", "Sketch", suppressed=True)]
    session = with_ids(fake())
    session.fail["sketch.create"] = lambda params: True
    report, _ = run(make_bundle(timeline, sketches={0: rect_sketch(0)}), session)
    item = report.items[0]
    assert item["status"] == SKETCH
    assert item["losses"][-1].code == FEATURE_NOT_SUPPORTED
    assert suppress_calls(session) == []


def test_suppressed_items_in_a_design_with_components_are_not_built(make_bundle, monkeypatch):
    from fusion2solidcraft.records import Bundle

    real = Bundle.components
    monkeypatch.setattr(Bundle, "components", lambda self: dict(real(self), occurrences=[{"id": "o1"}]))
    session = with_ids(fake())
    report, _ = run(suppress_second(make_bundle), session)
    assert report.items[2]["status"] == FALLBACK
    assert suppress_calls(session) == []


def test_report_counts_the_suppressed_items_apart(make_bundle):
    session = with_ids(fake())
    report, _ = run(suppress_second(make_bundle), session)
    assert report.counts() == {"converted": 1, "fallback": 0, "sketch": 1, "suppressed": 1}
    assert report.to_json()["counts"]["suppressed"] == 1
    assert report.efficiency() == pytest.approx(1 / 3)


def test_a_suppressed_feature_is_built_on_its_suppressed_sketch(make_bundle):
    """Fusion suppresses the features of a suppressed sketch too: SolidCraft builds the feature on the sketch first and
    suppresses the sketch after the last item."""
    timeline = [timeline_item(0, "Sketch1", "Sketch", suppressed=True),
                timeline_item(1, "Extrude1", "Extrude", suppressed=True)]
    features = {1: extrude_feature(1, "Extrude1", "Join")}
    bundle = make_bundle(timeline, features=features, sketches={0: rect_sketch(0)})
    session = with_ids(fake())
    session.bodies["Body1"] = box_mm(PLATE)
    report, _ = run(bundle, session)
    assert [i["status"] for i in report.items] == [SUPPRESSED, SUPPRESSED]
    assert [s["params"]["features"] for s in suppress_calls(session)] == [[FEATURE_ID], [SKETCH_ID]]


def test_a_refused_sketch_suppression_is_a_warning(make_bundle):
    timeline = [timeline_item(0, "Sketch1", "Sketch", suppressed=True)]
    session = with_ids(fake())
    session.fail["timeline.suppress"] = lambda params: True
    report, _ = run(make_bundle(timeline, sketches={0: rect_sketch(0)}), session)
    assert any("Sketch1" in w and "refused to suppress" in w for w in report.warnings)
