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

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bundles" / "construction_plane.fusion-bundle"


def context(bundle, index=0):
    return FeatureContext(bundle=bundle, index=index, feature=bundle.feature(index), bodies=BodyMap(),
                          params=ParamMap(bundle.parameters()), session=FakeSession())


def against(value, name):
    """Errors of value against one definition of the feature schema."""
    schema = _load_schema("feature")
    return validate(value, {"$ref": "#/definitions/" + name, "definitions": schema["definitions"]})


@pytest.fixture
def bundle():
    return load_bundle(str(FIXTURE))


def test_plane_record_matches_its_schema_definition(bundle):
    record = bundle.feature(0)
    assert record["type"] == "ConstructionPlane"
    assert against(record["properties"], "construction_plane_properties") == []
    assert against([], "construction_plane_properties") != []


def test_offset_plane(bundle):
    """The plane lies at z = lift (1.5 cm) over XY, and the offset keeps the parameter."""
    steps = MAPPERS["ConstructionPlane"](context(bundle))
    assert steps == [{"command": "construct.plane.offset", "params": {"base": "XY", "offset": "lift", "name": "Plane1"}}]


def test_offset_plane_on_the_opposite_side(bundle):
    params = bundle.parameters()
    for p in params:
        if p["role"] == "AlongDistance" and p["owner"] == 0:
            p["value"] = -p["value"]
    bundle.parameters = lambda: params
    steps = MAPPERS["ConstructionPlane"](context(bundle))
    assert steps[0]["params"]["offset"] == "-(lift)"


def test_plane_without_a_sketch_does_not_map(bundle):
    bundle.timeline = [i for i in bundle.timeline if i.type != "Sketch"]
    with pytest.raises(NotMapped, match="no sketch"):
        MAPPERS["ConstructionPlane"](context(bundle))


def test_plane_with_a_distance_that_disagrees_does_not_map(bundle):
    params = bundle.parameters()
    for p in params:
        if p["role"] == "AlongDistance" and p["owner"] == 0:
            p["value"] = 9.0
    bundle.parameters = lambda: params
    with pytest.raises(NotMapped, match="distance"):
        MAPPERS["ConstructionPlane"](context(bundle))


def test_plane_with_an_extra_offset_does_not_map(bundle):
    params = bundle.parameters()
    for p in params:
        if p["role"] == "ExtraOffset" and p["owner"] == 0:
            p["value"] = 0.1
    bundle.parameters = lambda: params
    with pytest.raises(NotMapped, match="ExtraOffset"):
        MAPPERS["ConstructionPlane"](context(bundle))


@pytest.mark.solidcraft
def test_live_plane_fixture(solidcraft_cli):
    """Plane1 converts. The extrude on it converts too."""
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(load_bundle(str(FIXTURE)), session, report, lambda *a: None)
        assert {i["index"]: i["status"] for i in report.items} == {0: "converted", 1: "sketch", 2: "converted"}
        assert report.items[0]["losses"] == []
        assert report.final_check["ok"], report.final_check
    finally:
        session.close()
