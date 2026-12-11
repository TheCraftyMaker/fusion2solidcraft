import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.picks import sketch_point_mm
from scfakes import FakeSession
from scshapes import Box, box_cm
from scbundles import Extent, extrude_feature
from extrude_support import TASK8, context, mapped, task8_bundle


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


def test_extrude_new_body_binds_token(make_bundle):
    bodies = BodyMap()
    bodies.bind("old", "Body1", "Supports")
    ctx = context(make_bundle, extrude_feature(1, "Extrude1"), [box_cm("t-new", "Body1", Box(0, 0, 0, 20, 10, 5))], bodies=bodies)
    p = mapped(ctx)
    assert p["operation"] == "new"
    assert p["body_name"] == bodies.sc_name("t-new")
    assert p["body_name"] != "Body1"


def test_extrude_new_body_several_bodies(make_bundle):
    ctx = context(make_bundle, extrude_feature(1, "Pegs"),
                  [box_cm("a", "Peg1", Box(0, 0, 0, 1, 1, 1)), box_cm("b", "Peg2", Box(5, 0, 0, 6, 1, 1))])
    p = mapped(ctx)
    assert p["body_names"] == ["Peg1", "Peg2"] and "body_name" not in p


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
