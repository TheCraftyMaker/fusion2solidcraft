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


def test_last_new_component_moves_at_once_with_a_loss(bundle):
    bundle.timeline = [i for i in bundle.timeline if i.index != 3]
    ctx = context(bundle, 0)
    commands = [s["command"] for s in MAPPERS["Occurrence"](ctx)]
    assert commands == ["component.create", "occurrence.move"]
    assert [loss.code for loss in ctx.losses] == ["fusion/feature.not-supported"]


def test_new_component_at_the_origin_is_not_moved(bundle):
    bundle.timeline = [i for i in bundle.timeline if i.index != 3]
    components = bundle.components()
    components["occurrences"][0]["transform"] = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    bundle.components = lambda: components
    ctx = context(bundle, 0)
    assert [s["command"] for s in MAPPERS["Occurrence"](ctx)] == ["component.create"]
    assert ctx.losses == []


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
    placements of export.step put them (x 30 to 50, and x -10 to 0 with y 40 to 60). The final compare with
    export.step fails, because SolidCraft 0.58 imports that assembly STEP with every body 30 mm too far in x; so the
    test checks the bodies against the STEP's own placements instead."""
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(load_bundle(str(FIXTURE)), session, report, lambda *a: None)
        statuses = {i["index"]: i["status"] for i in report.items}
        assert statuses[0] == "converted" and statuses[3] == "converted", report.items
        assert statuses[2] == "converted" and report.items[0]["losses"] == []
        boxes = {b["name"]: b["bbox"] for b in session.measure()["bodies"]}
        assert boxes["Body1"]["min"][:2] == pytest.approx([30.0, 0.0]) and boxes["Body1"]["max"][:2] == pytest.approx([50.0, 10.0])
        turned = boxes["Body1 (Support:2)"]
        assert turned["min"][:2] == pytest.approx([-10.0, 40.0], abs=1e-6) and turned["max"][:2] == pytest.approx([0.0, 60.0], abs=1e-6)
    finally:
        session.close()
