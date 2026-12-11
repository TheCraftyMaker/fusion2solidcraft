from pathlib import Path

import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.report import Report
from fusion2solidcraft.session import open_session
from scfakes import FakeSession

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bundles" / "components.fusion-bundle"
TURNED = [-2.220446049250313e-16, -1.0000000000000002, 0.0, 0.0, 1.0000000000000002, -2.220446049250313e-16, 0.0, 40.0,
          0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def against(value, name):
    """Errors of value against one definition of the feature schema."""
    schema = _load_schema("feature")
    return validate(value, {"$ref": "#/definitions/" + name, "definitions": schema["definitions"]})


@pytest.fixture
def bundle():
    return load_bundle(str(FIXTURE))


def context(bundle, index):
    return FeatureContext(bundle=bundle, index=index, feature=bundle.feature(index), bodies=BodyMap(),
                          params=ParamMap(bundle.parameters()), session=FakeSession())


def test_occurrence_records_match_their_schema_definition(bundle):
    for index in (0, 3):
        assert bundle.feature(index)["type"] == "Occurrence"
        assert against(bundle.feature(index)["properties"], "occurrence_properties") == []


def test_occurrence_places_component(bundle):
    """The first Occurrence makes the component Support and leaves it at the origin, because a second Occurrence of
    Support follows. That one moves Support:1 to x = 30 mm, then places a copy turned 90 degrees at y = 40 mm."""
    ctx = context(bundle, 0)
    assert MAPPERS["Occurrence"](ctx) == [{"command": "component.create", "params": {"name": "Support", "grounded": False}}]
    assert ctx.losses == []
    assert MAPPERS["Occurrence"](context(bundle, 3)) == [
        {"command": "occurrence.move", "params": {"occurrence": "Support:1", "to_matrix": [
            1.0, 0.0, 0.0, 30.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]}},
        {"command": "occurrence.copy", "params": {"component": "Support"}},
        {"command": "occurrence.move", "params": {"occurrence": "Support:2", "to_matrix": TURNED}},
    ]


def test_last_new_component_that_moves_does_not_map(bundle):
    """With no later Occurrence the component would move at once, and its features would be built in the world frame
    while Fusion's results are in the component frame."""
    bundle.timeline = [i for i in bundle.timeline if i.index != 3]
    with pytest.raises(NotMapped, match="world frame"):
        MAPPERS["Occurrence"](context(bundle, 0))


def test_new_component_at_the_origin_is_not_moved(bundle):
    bundle.timeline = [i for i in bundle.timeline if i.index != 3]
    components = bundle.components()
    components["occurrences"][0]["transform"] = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    bundle.components = lambda: components
    ctx = context(bundle, 0)
    assert [s["command"] for s in MAPPERS["Occurrence"](ctx)] == ["component.create"]
    assert ctx.losses == []


def state(bundle, names=("Support",)):
    from fusion2solidcraft.conversion_state import ConversionState as _State
    session = FakeSession()
    session.components = list(names)
    return _State(bundle, session, ParamMap([]))


def test_items_run_in_the_component_of_their_result_body(bundle):
    """The sketch takes the component of the extrude that uses it. Occurrence items change nothing."""
    from fusion2solidcraft.item_component import target_component as _target_component
    st = state(bundle)
    assert [_target_component(st, i) for i in (0, 1, 2, 3)] == [None, "Support", "Support", None]


def test_entering_a_component_activates_it_or_the_root(bundle):
    from fusion2solidcraft.item_component import enter_component as _enter_component
    st = state(bundle)
    _enter_component(st, bundle.timeline[1])
    st.session.components = []
    _enter_component(st, bundle.timeline[2])
    assert st.session.calls("activate") == [("activate", "Support"), ("activate", 0)]


def test_expected_box_of_a_moved_component_is_in_world_space(bundle):
    """Fusion's result box is in the component frame. After the second Occurrence, Support:1 stands at x = 30 mm."""
    from fusion2solidcraft.item_component import expected_in_world as _expected_in_world
    expected = {"bodies": [{"token": "t", "component": "Support", "bbox_cm": [0, 0, 0, 2, 1, 1]},
                           {"token": "r", "component": "Other", "bbox_cm": [0, 0, 0, 2, 1, 1]}]}
    assert _expected_in_world(bundle, 4, expected)["bodies"][0]["bbox_cm"] == pytest.approx([3, 0, 0, 5, 1, 1])
    assert _expected_in_world(bundle, 4, expected)["bodies"][1]["bbox_cm"] == [0, 0, 0, 2, 1, 1]
    assert _expected_in_world(bundle, 3, expected) == expected  # the component has not moved yet


def test_fallback_imports_into_the_component_of_the_body(bundle):
    from fusion2solidcraft.fallback import apply_fallback
    from fusion2solidcraft.report import Loss
    st = state(bundle)
    ctx = st.context(2, bundle.feature(2))
    st.session.checkpoint("cp")
    st.bodies.checkpoint("cp")
    st.session.step_bodies[bundle.result_step(2)] = [{"volume_mm3": 1.0}]
    apply_fallback(ctx, "cp", Loss("fusion/feature.not-supported", 2, "x"))
    assert st.session.calls("import_step") == [("import_step", bundle.result_step(2), ["Body1"], "Support")]
    # With no such component in SolidCraft the root takes the body.
    st2 = state(bundle, names=())
    ctx2 = st2.context(2, bundle.feature(2))
    st2.session.checkpoint("cp")
    st2.bodies.checkpoint("cp")
    st2.session.step_bodies[bundle.result_step(2)] = [{"volume_mm3": 1.0}]
    apply_fallback(ctx2, "cp", Loss("fusion/feature.not-supported", 2, "x"))
    assert st2.session.calls("import_step")[0][3:] == ()

def test_nested_occurrence_does_not_map(bundle):
    components = bundle.components()
    components["occurrences"][0]["parent"] = "Other:1"
    bundle.components = lambda: components
    with pytest.raises(NotMapped, match="nested"):
        MAPPERS["Occurrence"](context(bundle, 0))


def test_occurrence_that_components_json_does_not_list_does_not_map(bundle):
    components = bundle.components()
    components["occurrences"] = []
    bundle.components = lambda: components
    with pytest.raises(NotMapped, match="occurrence"):
        MAPPERS["Occurrence"](context(bundle, 0))


@pytest.mark.solidcraft
def test_live_components_fixture(solidcraft_cli):
    """Both Occurrence items convert. Support:1 stays at the origin while Extrude1 builds it, so Extrude1 passes its
    check, and the second Occurrence moves Support:1 to x = 30 mm and places the turned copy. The bodies are where the
    placements of export.step put them (x 30 to 50, and x -10 to 0 with y 40 to 60), and the final compare with
    export.step passes: it imports into the root component, so the placements are not applied twice."""
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(load_bundle(str(FIXTURE)), session, report, lambda *a: None)
        statuses = {i["index"]: i["status"] for i in report.items}
        assert statuses[0] == "converted" and statuses[3] == "converted", report.items
        assert statuses[2] == "converted" and report.items[0]["losses"] == []
        assert report.final_check["ok"], report.final_check
        boxes = {b["name"]: b["bbox"] for b in session.measure()["bodies"]}
        assert boxes["Body1"]["min"][:2] == pytest.approx([30.0, 0.0]) and boxes["Body1"]["max"][:2] == pytest.approx([50.0, 10.0])
        turned = boxes["Body1 (Support:2)"]
        assert turned["min"][:2] == pytest.approx([-10.0, 40.0], abs=1e-6) and turned["max"][:2] == pytest.approx([0.0, 60.0], abs=1e-6)
    finally:
        session.close()
