"""A feature that Fusion links from another component: the record names its source, and the mapper works as for its type."""
import pytest

from fusion2solidcraft.bundle import BundleRefused, load_bundle
from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.conversion_state import ConversionState as _State
from fusion2solidcraft.convert import convert
from fusion2solidcraft.item_component import enter_component as _enter_component
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.report import FEATURE_NOT_SUPPORTED, Report
from scfakes import FakeSession, box_cm, box_mm, extrude_feature, rect_sketch, timeline_item

PLATE = (0, 0, 0, 20, 10, 5)
WINDOW = {"name": "Extrude16", "component": "Window"}


def linked_bundle(make_bundle, linked_from, health="ok"):
    feature = dict(extrude_feature(1, "Extrude42"), linked_from=linked_from)
    return make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude42", "Extrude", health)],
                       features={1: feature}, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", *PLATE, component="Window")]}, steps={1: b"STEP-1"})


def fake():
    session = FakeSession()

    def new_plate(session, params):
        session.bodies[params["body_name"]] = box_mm(*PLATE)
        return {"created_bodies": [params["body_name"]], "changed_bodies": []}

    session.effects["solid.extrude"] = new_plate
    session.step_bodies = {b"STEP-1": [box_mm(*PLATE)], b"STEP-ALL": [box_mm(*PLATE)]}
    return session


def run(path, session):
    report = Report()
    convert(load_bundle(path), session, report, lambda *a: None)
    return report


def test_one_linked_feature_maps_like_its_type(make_bundle):
    session = fake()
    report = run(linked_bundle(make_bundle, WINDOW), session)
    assert [i["status"] for i in report.items] == ["sketch", "converted"]
    assert report.items[1]["losses"] == []
    assert session.calls("import_step") == []
    assert session.calls("insert_step") == [("insert_step", b"STEP-ALL")]


def test_several_linked_features_fall_back(make_bundle):
    session = fake()
    report = run(linked_bundle(make_bundle, [WINDOW, {"name": "Extrude17", "component": "Door"}]), session)
    item = report.items[1]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [FEATURE_NOT_SUPPORTED]
    assert item["losses"][0].message == "linked feature in 2 components"


def test_unknown_health_refuses_the_bundle(make_bundle):
    path = linked_bundle(make_bundle, WINDOW, health="unknown")
    with pytest.raises(BundleRefused, match="unknown"):
        load_bundle(path)


def test_linked_feature_runs_in_the_component_of_its_bodies(make_bundle):
    bundle = load_bundle(linked_bundle(make_bundle, WINDOW))
    components = bundle.components()
    components["occurrences"] = [{"name": "Window:1", "component": "Window"}]
    bundle.components = lambda: components
    session = FakeSession()
    session.components = ["Window"]
    state = _State(bundle, session, ParamMap([]))
    _enter_component(state, bundle.timeline[1])
    assert session.calls("activate") == [("activate", "Window")]
