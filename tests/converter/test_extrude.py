import json
from pathlib import Path
import subprocess
import sys
import time

import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import _final_compare, convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.picks import Unresolved, sketch_point_mm
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from fusion2solidcraft.session import StepFailed
from scfakes import FakeSession
from scshapes import Box, box_cm, box_topology
from scbundles import Extent, extrude_feature, profile_pick, rect_sketch, timeline_item
from sclive import live_step

PARAMS = [
    {"name": "detail_depth", "kind": "user", "expression": "1 mm", "value": 0.1, "unit": "mm", "owner": None, "role": None},
    {"name": "d1", "kind": "model", "expression": "detail_depth * 2", "value": 0.2, "unit": "mm", "owner": 1,
     "role": "AlongDistance"},
]
WHOLE = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]


def context(make_bundle, feature, result=None, bodies=None, params=(), profiles=None, sketch=None):
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, feature["name"], "Extrude")],
                       features={1: feature}, sketches={0: sketch or rect_sketch(0)},
                       results={1: result} if result is not None else None)
    bundle = load_bundle(path)
    session = FakeSession()
    session.profiles["Sketch1"] = WHOLE if profiles is None else profiles
    return FeatureContext(bundle=bundle, index=1, feature=bundle.feature(1), bodies=bodies or BodyMap(),
                          params=ParamMap(list(params)), session=session, sketches={0: "Sketch1"})


def mapped(ctx):
    steps = MAPPERS["Extrude"](ctx)
    assert [s["command"] for s in steps] == ["solid.extrude"]
    return steps[0]["params"]


def test_extrude_fixtures_match_the_schema():
    """Each shape of extrude_feature matches the schema. load_bundle also checks every record a test bundles."""
    schema = _load_schema("feature")
    records = [
        extrude_feature(1, "A"),
        extrude_feature(1, "B", "Cut", extent=Extent("TwoSides", one=("2 mm", 0.2), two=("3 mm", 0.3))),
        extrude_feature(1, "C", extent=Extent("Symmetric"),
                        extent_one={"type": "DistanceExtentDefinition", "isFullLength": True,
                                    "distance": {"expression": "4 mm", "value": 0.4}}),
        extrude_feature(1, "T", "Cut", extent_one={"type": "AllExtentDefinition", "direction": "Negative"}),
        extrude_feature(1, "D", start_extent={"type": "OffsetStartDefinition", "offset": {"expression": "1 mm", "value": 0.1}}),
    ]
    for record in records:
        assert validate(record, schema) == []
    assert validate(extrude_feature(1, "E", "Glue"), schema) != []


TASK8 = json.loads((Path(__file__).parent / "data" / "task8_extrude.json").read_text(encoding="utf-8"))


def task8_bundle(make_bundle):
    t = TASK8
    steps = {i: (Path(__file__).parent / "data" / ("task8_extrude_%d.step" % i)).read_bytes() for i in (3, 11)}
    return make_bundle(t["timeline"], features={int(i): f for i, f in t["features"].items()},
                       sketches={int(i): s for i, s in t["sketches"].items()},
                       results={int(i): r for i, r in t["results"].items()}, steps=steps,
                       parameters=t["parameters"])


def test_task8_symmetric_record_has_full_length():
    """Feature 3 is Symmetric. The add-in records symmetricExtent.isFullLength, so the length is whole or half. Fusion
    built it whole (bbox z -0.5..0.5 cm with h = 10 mm)."""
    one = TASK8["features"]["3"]["properties"]["extent_one"]
    assert TASK8["features"]["3"]["properties"]["extent_type"] == "Symmetric" and one["isFullLength"] is True
    assert TASK8["results"]["3"][0]["bbox_cm"][2::3] == [-0.5, 0.5]


@pytest.mark.parametrize("index", [1, 3, 5, 7, 9, 11])
def test_task8_extrude_records_map(make_bundle, index):
    """The Extrude records the add-in wrote in Fusion map. SolidCraft's region is the one Fusion recorded."""
    bundle = load_bundle(task8_bundle(make_bundle))
    feature = bundle.feature(index)
    pick = feature["picks"][0]
    sketch = bundle.sketch(pick["sketch_index"])
    session = FakeSession()
    session.profiles[sketch["name"]] = [{"index": 0, "area_mm2": pick["area_cm2"] * 100,
                                         "centroid_sketch": sketch_point_mm(sketch["transform"], pick["point_cm"])}]
    bodies = BodyMap()
    for participant in feature["picks"][1:]:
        bodies.bind(participant["token"], participant["name"])
    ctx = FeatureContext(bundle=bundle, index=index, feature=feature, bodies=bodies,
                         params=ParamMap(TASK8["parameters"]), session=session,
                         sketches={pick["sketch_index"]: sketch["name"]})
    p = mapped(ctx)
    assert p["sketch"] == sketch["name"] and p["profiles"] == [0]


def test_extrude_is_registered_by_its_timeline_type():
    from fusion2solidcraft.mappers import mapper_for

    assert mapper_for("Extrude") is MAPPERS["Extrude"]
    assert mapper_for("ExtrudeFeature") is MAPPERS["Extrude"]
    assert mapper_for("adsk::fusion::ExtrudeFeature") is MAPPERS["Extrude"]
    assert mapper_for("Mystery") is None


def test_extrude_one_sided_join(make_bundle):
    feature = extrude_feature(1, "Boss", "Join", extent=Extent(one=("3 mm", 0.3)))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Plate", Box(0, 0, 0, 20, 10, 8))]))
    assert p == {
        "name": "Boss",
        "sketch": "Sketch1",
        "profiles": [0],
        "exact_regions": True,
        "operation": "join",
        "distance": "3 mm",
        "all_bodies_touched": True,
    }


def participant(token, name, component="Body"):
    return {"kind": "body", "role": "participant", "token": token, "name": name, "component": component}


@pytest.mark.parametrize("operation, op", [("Join", "join"), ("Cut", "cut"), ("Intersect", "intersect")])
def test_participants_are_the_targets(make_bundle, operation, op):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    bodies.bind("t2", "Lid")
    bodies.bind("t3", "Other")
    feature = extrude_feature(1, "Extrude1", operation, picks=[profile_pick(), participant("t2", "Lid"), participant("t1", "Plate")])
    p = mapped(context(make_bundle, feature, [], bodies))
    assert p["operation"] == op and p["targets"] == ["Lid", "Plate"]


def test_participant_not_in_solidcraft_is_unresolved(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", "Cut", picks=[profile_pick(), participant("t1", "Plate"), participant("gone", "Ghost")])
    with pytest.raises(Unresolved):
        MAPPERS["Extrude"](context(make_bundle, feature, [], bodies))


@pytest.mark.parametrize("operation", ["Join", "Cut", "Intersect"])
def test_without_participants_every_touched_body_takes_part(make_bundle, operation):
    """Fusion's default participants are the bodies the extrude touches; SolidCraft's all_bodies_touched is the same."""
    p = mapped(context(make_bundle, extrude_feature(1, "Extrude1", operation), []))
    assert p["all_bodies_touched"] is True and "targets" not in p


def test_participants_replace_all_bodies_touched(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    p = mapped(context(make_bundle, extrude_feature(1, "Extrude1", "Cut", picks=[profile_pick(), participant("t1", "Plate")]), [],
                       bodies))
    assert p["targets"] == ["Plate"] and "all_bodies_touched" not in p


def test_new_body_ignores_participants(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(), participant("t1", "Plate")])
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", Box(0, 0, 0, 1, 1, 1))], bodies))
    assert "targets" not in p and "all_bodies_touched" not in p


def test_extrude_two_sided_cut(make_bundle):
    feature = extrude_feature(1, "Slot", "Cut", extent=Extent("TwoSides", one=("2 mm", 0.2), two=("3 mm", 0.3)))
    p = mapped(context(make_bundle, feature, []))
    assert p["operation"] == "cut"
    assert p["distance"] == "2 mm" and p["distance2"] == "3 mm"
    assert "direction" not in p and "targets" not in p


def test_extrude_two_sided_record_from_the_add_in(make_bundle):
    """The add-in's record of a TwoSides join: both extents carry a distance, the second taper is set."""
    feature = extrude_feature(1, "Rib", "Join", extent=Extent("TwoSides", one=("-detail_depth", -0.1), two=("2 mm", 0.2)))
    assert validate(feature, _load_schema("feature")) == []
    assert feature["properties"]["extent_one"]["distance"] and feature["properties"]["extent_two"]["distance"]
    p = mapped(context(make_bundle, feature, [], params=PARAMS[:1]))
    assert (p["operation"], p["distance"], p["distance2"]) == ("join", "-detail_depth", "2 mm")


def test_extrude_symmetric(make_bundle):
    one = {"type": "DistanceExtentDefinition", "distance": {"expression": "4 mm", "value": 0.4}, "isFullLength": True}
    feature = extrude_feature(1, "Rib", extent=Extent("Symmetric"), extent_one=one)
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", Box(0, 0, -2, 1, 1, 2))]))
    assert p["direction"] == "symmetric" and p["convention"] == "total_distance" and p["distance"] == "4 mm"
    one["isFullLength"] = False
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", Box(0, 0, -2, 1, 1, 2))]))
    assert p["convention"] == "legacy_per_side"


def test_extrude_symmetric_without_full_length_does_not_map(make_bundle):
    one = {"type": "DistanceExtentDefinition", "distance": {"expression": "4 mm", "value": 0.4}}
    feature = extrude_feature(1, "Rib", extent=Extent("Symmetric"), extent_one=one)
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert "isFullLength" in err.value.reason


@pytest.mark.parametrize("direction, expected", [("Positive", None), ("Negative", "negative")])
def test_extrude_through_all(make_bundle, direction, expected):
    feature = extrude_feature(1, "Hole", "Cut", extent_one={"type": "AllExtentDefinition", "direction": direction})
    p = mapped(context(make_bundle, feature, []))
    assert p["through_all"] is True and p.get("direction") == expected and "distance" not in p


@pytest.mark.parametrize("extent", [{"type": "AllExtentDefinition"},
                                    {"type": "AllExtentDefinition", "direction": "Symmetric"}])
def test_extrude_through_all_without_a_side_does_not_map(make_bundle, extent):
    with pytest.raises(NotMapped):
        MAPPERS["Extrude"](context(make_bundle, extrude_feature(1, "Hole", "Cut", extent_one=extent), []))


def test_extrude_new_body_binds_token(make_bundle):
    bodies = BodyMap()
    bodies.bind("old", "Body1", "Supports")
    ctx = context(make_bundle, extrude_feature(1, "Extrude1"), [box_cm("t-new", "Body1", Box(0, 0, 0, 20, 10, 5))], bodies)
    p = mapped(ctx)
    assert p["operation"] == "new"
    assert p["body_name"] == bodies.sc_name("t-new")
    assert p["body_name"] != "Body1"


def test_extrude_new_body_several_bodies(make_bundle):
    ctx = context(make_bundle, extrude_feature(1, "Pegs"),
                  [box_cm("a", "Peg1", Box(0, 0, 0, 1, 1, 1)), box_cm("b", "Peg2", Box(5, 0, 0, 6, 1, 1))])
    p = mapped(ctx)
    assert p["body_names"] == ["Peg1", "Peg2"] and "body_name" not in p


def test_extrude_distance_uses_parameter_expression(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent=Extent(one=("2 mm", 0.2)))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))], params=PARAMS))
    assert p["distance"] == "detail_depth * 2"


def test_extrude_formula_without_unit_uses_the_value(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent=Extent(one=("2*3", 0.6)))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))]))
    assert p["distance"] == "6.0 mm"


def test_extrude_start_offset(make_bundle):
    feature = extrude_feature(1, "Extrude1", start_extent={"type": "OffsetStartDefinition", "offset": {"expression": "1 mm", "value": 0.1}})
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))]))
    assert p["start_offset"] == "1 mm"


@pytest.mark.parametrize("change, reason", [
    ({"operation": "NewComponent"}, "operation"),
    ({"operation": None}, "operation"),
    ({"extent_type": None}, "extent type"),
    ({"extent_one": None}, "extent"),
    ({"taper_angle_one": {"expression": "5 deg", "value": 0.087}}, "taper"),
    ({"taper_angle_one": None}, "taper"),
    ({"extent_one": {"type": "ToEntityExtentDefinition"}}, "ToEntityExtentDefinition"),
    ({"start_extent": {"type": "FromEntityStartDefinition"}}, "start"),
    ({"start_extent": None}, "start"),
    ({"is_thin_extrude": True}, "thin"),
    ({"is_thin_extrude": None}, "thin"),
    ({"is_solid": False}, "surface"),
])
def test_extrude_options_that_do_not_map(make_bundle, change, reason):
    feature = extrude_feature(1, "Extrude1", **change)
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert reason in err.value.reason
    assert err.value.suggestion


def test_extrude_without_profile_does_not_map(make_bundle):
    feature = extrude_feature(1, "Extrude1")
    feature["picks"] = []
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert "profile" in err.value.reason


def test_extrude_on_a_sketch_that_failed(make_bundle):
    ctx = context(make_bundle, extrude_feature(1, "Extrude1"), [])
    ctx.sketches[0] = None
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "sketch" in err.value.reason


def test_profile_point_goes_through_the_sketch_transform(make_bundle):
    """A sketch on a plane at z = 3 cm whose x axis is world +Y and y axis world -X, moved to world (1, 2, 3) cm."""
    sketch = rect_sketch(0)
    sketch["transform"] = [0, -1, 0, 1, 1, 0, 0, 2, 0, 0, 1, 3, 0, 0, 0, 1]
    profiles = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]},
                {"index": 1, "area_mm2": 200.0, "centroid_sketch": [40.0, 5.0]}]
    # Sketch (4, 0.5) cm lies at world (1 - 0.5, 2 + 4, 3) cm.
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(0.5, 6.0, 3.0))])
    p = mapped(context(make_bundle, feature, [], profiles=profiles, sketch=sketch))
    assert p["profiles"] == [1]


def test_profile_concave_region_chosen_by_area(make_bundle):
    """The centroid of an L region lies outside it: with no centroid match, the one region of that area is taken."""
    profiles = [{"index": 0, "area_mm2": 75.0, "centroid_sketch": [3.0, 3.0]},
                {"index": 1, "area_mm2": 125.0, "centroid_sketch": [12.0, 6.0]}]
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(0.9, 0.2, 0.0), area=1.25)])
    assert mapped(context(make_bundle, feature, [], profiles=profiles))["profiles"] == [1]


def test_profile_ambiguous_area_is_unresolved(make_bundle):
    profiles = [{"index": 0, "area_mm2": 100.0, "centroid_sketch": [5.0, 5.0]},
                {"index": 1, "area_mm2": 100.0, "centroid_sketch": [15.0, 5.0]}]
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(1.0, 0.9, 0.0), area=1.0)])
    with pytest.raises(Unresolved):
        MAPPERS["Extrude"](context(make_bundle, feature, [], profiles=profiles))


def test_profile_area_mismatch_is_unresolved(make_bundle):
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(area=2.1)])
    with pytest.raises(Unresolved) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert "area" in err.value.reason


def test_several_profiles_of_one_sketch(make_bundle):
    profiles = [{"index": 0, "area_mm2": 100.0, "centroid_sketch": [5.0, 5.0]},
                {"index": 1, "area_mm2": 100.0, "centroid_sketch": [15.0, 5.0]}]
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(0.5, 0.5, 0.0), area=1.0)])
    feature["picks"].append(dict(feature["picks"][0], point_cm=[1.5, 0.5, 0.0]))
    assert mapped(context(make_bundle, feature, [], profiles=profiles))["profiles"] == [0, 1]


def test_body_face_as_profile(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", "Join")
    feature["picks"] = [{"kind": "face", "role": "profile", "body_token": "t1", "point_cm": [1.0, 0.5, 0.5],
                         "surface": "Plane", "area_cm2": 2.0}]
    ctx = context(make_bundle, feature, [], bodies)
    ctx.session.topo["Plate"] = box_topology("Plate", Box(0, 0, 0, 20, 10, 5))
    p = mapped(ctx)
    assert p["faces"] == [[10.0, 5.0, 5.0]] and "sketch" not in p


PLATE_BOX = [20, 10, 5, [0, 0, 0]]
BOSS_BOX = [5, 5, 3, [5, 2.5, 5]]


@pytest.mark.solidcraft
def test_live_extrude_fixture(make_bundle, solidcraft_cli, tmp_path):
    """A new 5 mm plate (20 x 10 mm), then a 5 x 5 mm boss in its middle: a two-sided join, 3 mm up and 2 mm
    down into the plate."""
    boss = rect_sketch(2, "Sketch2", 0.5, 0.5)
    boss["transform"] = [1, 0, 0, 0.5, 0, 1, 0, 0.25, 0, 0, 1, 0.5, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude")]
    features = {
        1: extrude_feature(1, "Extrude1", extent=Extent(one=("5 mm", 0.5))),
        3: extrude_feature(3, "Extrude2", "Join",
                           extent=Extent("TwoSides", one=("3 mm", 0.3), two=("detail_depth * 2", 0.2)),
                           picks=[profile_pick(sketch=2, point=(0.75, 0.5, 0.5), area=0.25)]),
    }
    plate = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))
    joined = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 8))
    joined.update(faces=11, edges=24, volume_cm3=(1000 + 75) / 1000.0, area_cm2=(700 + 60) / 100.0)
    params = [dict(PARAMS[0])]
    export = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, BOSS_BOX])
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: boss},
                       results={1: [plate], 3: [joined]}, parameters=params, export=export)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted", "sketch", "converted"], report.items
        assert all(not i["losses"] for i in report.items if i["status"] == "converted")
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(1075.0)
        assert report.final_check["ok"] is True, report.final_check
        session.batch([{"command": "parameters.change", "params": {"name": "detail_depth", "expression": "2 mm"}}])
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(1075.0)
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_cut_only_cuts_its_participant(make_bundle, solidcraft_cli, tmp_path):
    """Two 20 x 10 x 5 mm plates 10 mm apart. A 2 mm deep slot sketched across both cuts only Body1 in Fusion."""
    slot = rect_sketch(4, "Sketch3", 2.0, 0.2)
    slot["transform"] = [1, 0, 0, 1.5, 0, 1, 0, 0.4, 0, 0, 1, 0, 0, 0, 0, 1]
    second = rect_sketch(2, "Sketch2")
    second["transform"] = [1, 0, 0, 3.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude"),
                timeline_item(4, "Sketch3", "Sketch"), timeline_item(5, "Extrude3", "Extrude")]
    features = {
        1: extrude_feature(1, "Extrude1"),
        3: extrude_feature(3, "Extrude2", picks=[profile_pick(sketch=2, point=(4.0, 0.5, 0.0))]),
        5: extrude_feature(5, "Extrude3", "Cut", extent=Extent(one=("2 mm", 0.2)),
                           picks=[profile_pick(sketch=4, point=(2.5, 0.5, 0.0), area=0.4), participant("t1", "Body1")]),
    }
    plate1, plate2 = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5)), box_cm("t2", "Body2", Box(30, 0, 0, 50, 10, 5))
    notched = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))
    notched.update(faces=10, edges=24, volume_cm3=0.98, area_cm2=7.2)
    export = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, [20, 10, 5, [30, 0, 0]]])
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: second, 4: slot},
                       results={1: [plate1], 3: [plate2], 5: [notched]}, export=export)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted"] * 3, report.items
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes == {"Body1": pytest.approx(980.0), "Body2": pytest.approx(1000.0)}
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_task8_extrudes_convert(make_bundle, solidcraft_cli):
    """The Task 8 records from Fusion, converted in SolidCraft. Every Extrude converts: the symmetric Extrude2 records
    isFullLength, the TwoSides Extrude3 maps its two distances, and the Intersect Extrude6 carries its participant pick
    (Body2), so SolidCraft does not take Body1 (see test_live_solidcraft_intersect_takes_untouched_bodies)."""
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(load_bundle(task8_bundle(make_bundle)), session, report, lambda *a: None)
        statuses = {i["index"]: i["status"] for i in report.items}
        assert statuses == {0: "sketch", 1: "converted", 2: "sketch", 3: "converted", 4: "sketch", 5: "converted",
                            6: "sketch", 7: "converted", 8: "sketch", 9: "converted", 10: "sketch",
                            11: "converted"}, report.items
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes == {"Body1": pytest.approx(1052.3, rel=1e-3), "Body2": pytest.approx(293.6, rel=1e-3),
                           "Body3": pytest.approx(628.3, rel=1e-3)}
    finally:
        session.close()

@pytest.mark.solidcraft
def test_live_solidcraft_intersect_takes_untouched_bodies(solidcraft_cli):
    """SolidCraft 0.58: an intersect with all_bodies_touched also takes a body it does not touch, and removes it or
    refuses the step. Fusion leaves such a body as it is. When this test fails, SolidCraft follows Fusion and an
    intersect without participant picks can convert."""
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 25, "width": 10, "height": 5, "corner": [0, 0, 0],
                                                "body_name": "Far"}},
            {"command": "solid.cylinder", "params": {"radius": 5, "height": 10, "base": [50, 0, -5],
                                                     "body_name": "Near", "operation": "new"}},
            {"command": "sketch.create", "params": {"name": "S", "plane": "XY"}},
            {"command": "sketch.line", "params": {"points": [[48, -10], [60, -10], [60, 10], [48, 10], [48, -10]]}},
            {"command": "sketch.finish", "params": {}},
        ])
        try:
            session.batch([{"command": "solid.extrude", "params": {
                "sketch": "S", "profiles": [0], "exact_regions": True, "operation": "intersect", "distance": "5 mm",
                "all_bodies_touched": True}}])
        except StepFailed as err:
            assert "Far" in err.message
            return
        assert "Far" not in session.body_names()
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_fallback_imports_fusion_bodies(make_bundle, solidcraft_cli, tmp_path):
    """An item with no mapping that changes the plate: the plate is removed and the STEP body takes its name."""
    joined_step = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, BOSS_BOX])
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Mystery1", "Mystery")]
    picks = [{"kind": "body", "role": "target", "token": "t1", "name": "Body1", "component": "Body"}]
    joined = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 8))
    joined.update(faces=11, edges=24, volume_cm3=1.075, area_cm2=7.6)
    features = {1: extrude_feature(1, "Extrude1"),
                2: {"index": 2, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": picks}}
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))], 2: [joined]},
                       steps={2: joined_step}, export=joined_step)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted", "fallback"], report.items
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(1075.0)
        assert report.final_check["ok"] is True, report.final_check
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_fallback_removes_a_merged_join_participant(make_bundle, solidcraft_cli, tmp_path):
    """Two plates side by side, then an item with no mapping that joins both (as Extrude57 in the police station
    design). Fusion merges Body2 into Body1, so components.json lists only Body1 and the result only Body1."""
    merged_step = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, [20, 10, 5, [20, 0, 0]]])
    second = rect_sketch(2, "Sketch2")
    second["transform"] = [1, 0, 0, 2.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude"),
                timeline_item(4, "Mystery1", "Mystery")]
    features = {1: extrude_feature(1, "Extrude1"), 3: extrude_feature(3, "Extrude2", picks=[profile_pick(sketch=2, point=(3.0, 0.5, 0.0))]),
                4: {"index": 4, "name": "Mystery1", "type": "Mystery", "properties": {},
                    "picks": [participant("t1", "Body1"), participant("t2", "Body2")]}}
    merged = box_cm("t1", "Body1", Box(0, 0, 0, 40, 10, 5))
    components = [{"id": "c1", "name": "Body", "bodies": [{"token": "t1", "name": "Body1"}]}]
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: second},
                       results={1: [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))],
                                3: [box_cm("t2", "Body2", Box(20, 0, 0, 40, 10, 5))], 4: [merged]},
                       steps={4: merged_step}, export=merged_step, components=components)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted"] * 2 + ["fallback"], report.items
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(2000.0)
        assert report.final_check["ok"] is True, report.final_check
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_final_compare_leaves_earlier_features_alone(make_bundle, solidcraft_cli, tmp_path):
    """SolidCraft 0.58: body.rename also renames the body that an earlier feature names, when that body is gone. The
    export.step body B takes the name of the removed body B, as `Window (2)` did in the police station design, so the
    final compare must not rename what it imports."""
    export = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch")], export=export)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 1, "width": 1, "height": 1, "body_name": "B"}},
            {"command": "solid.remove", "params": {"bodies": ["B"]}},
            {"command": "solid.box", "params": {"length": 20, "width": 10, "height": 5, "body_name": "Plate"}},
        ])
        assert _final_compare(load_bundle(path), session)["ok"] is True
        assert session.body_names() == ["Plate"]
    finally:
        session.close()


def _tree_memory_mb(pid):
    """(private, working set) memory in MB of a process and its child processes (Windows), or None elsewhere."""
    if sys.platform != "win32":
        return None
    command = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,PrivatePageCount,WorkingSetSize"
               " | ConvertTo-Json")
    procs = json.loads(subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                                      text=True).stdout)
    tree, grew = {pid}, True
    while grew:
        grew = False
        for proc in procs:
            if proc["ParentProcessId"] in tree and proc["ProcessId"] not in tree:
                tree.add(proc["ProcessId"])
                grew = True
    mine = [proc for proc in procs if proc["ProcessId"] in tree]
    return (round(sum(int(p["PrivatePageCount"]) for p in mine) / 1e6),
            round(sum(int(p["WorkingSetSize"]) for p in mine) / 1e6))


@pytest.mark.solidcraft
def test_live_long_conversion(make_bundle, solidcraft_cli, tmp_path):
    """62 items: a 60 x 30 x 5 mm plate, then 30 sketches with a 2 x 2 mm square and 30 joins of 1 mm on the plate."""
    n = 30
    spots = [(3 + 6 * (k % 10), 5 + 10 * (k // 10)) for k in range(n)]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    sketches = {0: rect_sketch(0, "Sketch1", 6.0, 3.0)}
    features = {1: extrude_feature(1, "Extrude1", picks=[profile_pick(point=(3.0, 1.5, 0.0), area=18.0)])}
    plate = box_cm("t1", "Body1", Box(0, 0, 0, 60, 30, 5))
    results = {1: [plate]}
    for k, (x, y) in enumerate(spots, 1):
        s, e = 2 * k, 2 * k + 1
        sketch = rect_sketch(s, "Sketch%d" % (k + 1), 0.2, 0.2)
        sketch["transform"] = [1, 0, 0, x / 10, 0, 1, 0, y / 10, 0, 0, 1, 0.5, 0, 0, 0, 1]
        sketches[s] = sketch
        timeline += [timeline_item(s, sketch["name"], "Sketch"), timeline_item(e, "Extrude%d" % (k + 1), "Extrude")]
        pick = profile_pick(sketch=s, point=(x / 10 + 0.1, y / 10 + 0.1, 0.5), area=0.04)
        features[e] = extrude_feature(e, "Extrude%d" % (k + 1), "Join", extent=Extent(one=("1 mm", 0.1)), picks=[pick])
        body = box_cm("t1", "Body1", Box(0, 0, 0, 60, 30, 6))
        body.update(faces=6 + 5 * k, edges=12 + 12 * k, volume_cm3=(9000 + 4 * k) / 1000.0,
                    area_cm2=(2 * (1800 + 300 + 150) + 8 * k) / 100.0)
        results[e] = [body]
    export = live_step(solidcraft_cli, tmp_path, [[60, 30, 5, [0, 0, 0]]] + [[2, 2, 1, [x, y, 5]] for x, y in spots])
    path = make_bundle(timeline, features=features, sketches=sketches, results=results, export=export)

    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        pid = session._client._proc.pid
        start_mb = _tree_memory_mb(pid)
        times = []
        last = [time.perf_counter()]

        def progress(index, total, label):
            now = time.perf_counter()
            times.append(now - last[0])
            last[0] = now

        report = Report()
        began = time.perf_counter()
        convert(load_bundle(path), session, report, progress)
        total_s = time.perf_counter() - began
        end_mb = _tree_memory_mb(pid)
        print("\nlong conversion: %d items in %.2f s, %.3f s per item (max %.3f s); SolidCraft memory "
              "(private, working set) %s MB at start, %s MB at end" % (len(times), total_s, total_s / len(times),
                                                                       max(times), start_mb, end_mb))
        statuses = [i["status"] for i in report.items]
        assert len(statuses) == 62
        assert statuses.count("converted") == 31 and statuses.count("sketch") == 31, report.items
        assert report.final_check["ok"] is True, report.final_check
    finally:
        session.close()


@pytest.mark.parametrize("extra", [{"read_errors": ["picks participant: RuntimeError"]},
                                   {"unreadable_picks": ["ConstructionPlane"]}])
@pytest.mark.parametrize("operation", ["Join", "Cut", "Intersect", "NewBody"])
def test_an_extrude_whose_selection_was_not_read_completely_does_not_map(make_bundle, operation, extra):
    """A failed read of participantBodies must not turn into all_bodies_touched."""
    feature = extrude_feature(1, "Extrude1", operation, **extra)
    with pytest.raises(NotMapped, match="could not read|does not record") as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert err.value.suggestion


def test_integer_operation_and_extent_type_match_the_schema(make_bundle):
    """The add-in's _enum writes the number for a value that its table does not know."""
    schema = _load_schema("feature")
    assert validate(extrude_feature(1, "A", 7), schema) == []
    assert validate(extrude_feature(1, "A", extent=Extent(9)), schema) == []
    assert validate(extrude_feature(1, "A", extent_one={"type": "AllExtentDefinition", "direction": 3}), schema) == []
    assert validate(extrude_feature(1, "A", True), schema) != []
    assert validate(extrude_feature(1, "A", 1.5), schema) != []


@pytest.mark.parametrize("kwargs, message", [({"operation": 7}, "unknown operation value 7"),
                                             ({"extent": Extent(9)}, "unknown extent_type value 9")])
def test_an_integer_enum_falls_back_and_does_not_refuse_the_bundle(make_bundle, kwargs, message):
    feature = extrude_feature(1, "Extrude1", **kwargs)
    with pytest.raises(NotMapped, match=message):
        MAPPERS["Extrude"](context(make_bundle, feature, []))
