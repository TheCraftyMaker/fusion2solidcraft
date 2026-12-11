import math
from pathlib import Path

import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.picks import Unresolved
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm, box_topology
from scbundles import rect_sketch, timeline_item

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bundles" / "emboss.fusion-bundle"
PARAMS = [
    {"name": "relief", "kind": "user", "expression": "1 mm", "value": 0.1, "unit": "mm", "owner": None, "role": None},
    {"name": "d1", "kind": "model", "expression": "relief", "value": 0.1, "unit": "mm", "owner": 1, "role": "Depth"},
]
ZERO = {"expression": "0.00 mm", "value": 0.0}


def against(value, name):
    """Errors of value against one definition of the feature schema."""
    schema = _load_schema("feature")
    return validate(value, {"$ref": "#/definitions/" + name, "definitions": schema["definitions"]})


def emboss_feature(depth=("relief", 0.1), face=None, profile=None, **extra):
    props = {"depth": {"expression": depth[0], "value": depth[1]}, "horizontal_distance": ZERO,
             "vertical_distance": ZERO, "rotation_angle": {"expression": "0.00 rad", "value": 0.0},
             "is_tangent_chain": True}
    props.update(extra)
    face = face or {"kind": "face", "role": "faces", "token": "f", "body_token": "t1", "point_cm": [1.0, 0.5, 1.0],
                    "surface": "Plane", "area_cm2": 2.0}
    profile = profile or {"kind": "profile", "role": "profiles", "sketch_index": 0, "point_cm": [1.0, 0.5, 1.0],
                          "area_cm2": 0.28}
    return {"index": 1, "name": "Emboss1", "type": "Emboss", "properties": props, "picks": [face, profile]}


def context(make_bundle, feature, result_volume_cm3, topology=None, volume_mm3=2000.0):
    result = [box_cm("t1", "Plate", Box(0, 0, 0, 20, 10, 10))]
    result[0]["volume_cm3"] = result_volume_cm3
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Emboss1", "Emboss")],
                       features={1: feature}, sketches={0: rect_sketch(0)}, results={1: result}, parameters=PARAMS)
    bundle = load_bundle(path)
    session = FakeSession({"Plate": dict(box_mm(Box(0, 0, 0, 20, 10, 10)), volume_mm3=volume_mm3)},
                          {"Plate": topology or box_topology("Plate", Box(0, 0, 0, 20, 10, 10))})
    session.profiles["Sketch1"] = [{"index": 0, "area_mm2": 28.0, "centroid_sketch": [10.0, 5.0]}]
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    return FeatureContext(bundle=bundle, index=1, feature=bundle.feature(1), bodies=bodies,
                          params=ParamMap(PARAMS), session=session, sketches={0: "Sketch1"})


def mapped(ctx):
    steps = MAPPERS["Emboss"](ctx)
    assert [s["command"] for s in steps] == ["solid.emboss"]
    return steps[0]["params"]


def test_emboss_records_match_their_schema_definition():
    bundle = load_bundle(str(FIXTURE))
    record = bundle.feature(4)
    assert record["type"] == "Emboss"
    assert against(record["properties"], "emboss_properties") == []
    broken = dict(record["properties"])
    del broken["depth"]
    assert against(broken, "emboss_properties") != []


def test_emboss_flat(make_bundle):
    p = mapped(context(make_bundle, emboss_feature(), 2.0283))
    assert p == {"name": "Emboss1", "sketch": "Sketch1", "profiles": [0], "depth": "relief", "face": [10.0, 5.0, 10.0],
                 "mode": "emboss"}


def test_deboss(make_bundle):
    assert mapped(context(make_bundle, emboss_feature(), 1.9717))["mode"] == "deboss"


def test_emboss_on_cylinder(make_bundle):
    area = 2 * math.pi * 10 * 20
    cylinder = {"body": "Plate", "edges": [], "faces": [
        {"index": 0, "name": "F0", "area": area, "surface_type": "cylinder", "centroid": [0, 0, 10],
         "cylinder": {"origin": [0, 0, 0], "axis": [0, 0, 1], "radius": 10.0}}]}
    face = {"kind": "face", "role": "faces", "token": "f", "body_token": "t1", "point_cm": [1.0, 0.0, 1.0],
            "surface": "Cylinder", "area_cm2": area / 100}
    p = mapped(context(make_bundle, emboss_feature(face=face), 2.0283, topology=cylinder))
    assert p["face"] == [10.0, 0.0, 10.0] and p["mode"] == "emboss"


def test_emboss_face_of_another_type_is_unresolved(make_bundle):
    face = {"kind": "face", "role": "faces", "token": "f", "body_token": "t1", "point_cm": [1.0, 0.5, 1.0],
            "surface": "Cylinder", "area_cm2": 2.0}
    with pytest.raises(Unresolved):
        MAPPERS["Emboss"](context(make_bundle, emboss_feature(face=face), 2.0283))


def test_emboss_of_a_sketch_text_does_not_map(make_bundle):
    text = {"kind": "sketch_curve", "role": "profiles", "sketch_index": 0, "curve_id": "c0", "point": [1, 1, 1]}
    with pytest.raises(NotMapped, match="text"):
        MAPPERS["Emboss"](context(make_bundle, emboss_feature(profile=text), 2.0283))


@pytest.mark.parametrize("key", ["horizontal_distance", "vertical_distance", "rotation_angle"])
def test_emboss_with_an_offset_or_rotation_does_not_map(make_bundle, key):
    feature = emboss_feature(**{key: {"expression": "1 mm", "value": 0.1}})
    with pytest.raises(NotMapped, match=key):
        MAPPERS["Emboss"](context(make_bundle, feature, 2.0283))


def test_emboss_with_an_unread_depth_does_not_map(make_bundle):
    feature = emboss_feature(depth=("x", 0.1))
    feature["properties"]["depth"] = None
    with pytest.raises(NotMapped, match="depth"):
        MAPPERS["Emboss"](context(make_bundle, feature, 2.0283))


def test_emboss_that_changes_no_volume_does_not_map(make_bundle):
    with pytest.raises(NotMapped, match="emboss or deboss"):
        MAPPERS["Emboss"](context(make_bundle, emboss_feature(), 2.0))


@pytest.mark.solidcraft
def test_live_emboss_fixture(solidcraft_cli):
    """The fixture embosses a circle profile (no text) on the top face of the box, so it converts, with the plane."""
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(load_bundle(str(FIXTURE)), session, report, lambda *a: None)
        statuses = {i["index"]: i["status"] for i in report.items}
        assert statuses == {0: "sketch", 1: "converted", 2: "converted", 3: "sketch", 4: "converted"}, report.items
        assert report.final_check["ok"], report.final_check
    finally:
        session.close()
