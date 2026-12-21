"""Revolve: the extent, the axis, the profiles and the target of a to-object extent."""
import pytest

import fusion as fx

import fusion_sketch as fs
from fusion_bundle_export.export_features import read_feature
from fusion_bundle_export.export_picks import read_picks
from feature_support import check_schema, param


def axis(name="Z Axis", direction=(0, 0, 1)):
    geometry = fx.Obj("InfiniteLine3D", origin=fx.P(0, 0, 0), direction=fx.P(*direction))
    return fx.Obj("ConstructionAxis", name=name, geometry=geometry)


def revolve(extent, **over):
    attrs = dict(operation=3, extentDefinition=extent, isSolid=True, isProjectAxis=False, profile=fx.Coll([fs.profile()]),
                 axis=axis(), participantBodies=fx.Coll([]))
    attrs.update(over)
    return fx.Obj("RevolveFeature", **attrs)


def angle(value, symmetric=False):
    return fx.Obj("AngleExtentDefinition", angle=param("%g deg" % value, value * 3.141592653589793 / 180),
                  isSymmetric=symmetric)


def test_one_side_angle_record():
    rec = read_feature(4, "Revolve1", "Revolve", revolve(angle(90)))
    check_schema(rec)
    p = rec["properties"]
    assert p["operation"] == "NewBody" and p["is_solid"] is True and p["is_project_axis"] is False
    assert p["extent"] == {"type": "AngleExtentDefinition", "angle": {"expression": "90 deg", "value": pytest.approx(1.5707963)},
                           "is_symmetric": False}
    assert "read_errors" not in p
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("profile", "profile"), ("axis", "axis")]
    assert rec["picks"][1]["name"] == "Z Axis" and rec["picks"][1]["direction"] == [0, 0, 1]


def test_symmetric_angle_record():
    p = read_feature(4, "Revolve1", "Revolve", revolve(angle(60, True)))["properties"]
    assert p["extent"]["is_symmetric"] is True and p["extent"]["angle"]["expression"] == "60 deg"


def test_two_sides_angle_record():
    extent = fx.Obj("TwoSidesAngleExtentDefinition", angleOne=param("30 deg", 0.5236), angleTwo=param("45 deg", 0.7854))
    rec = read_feature(4, "Revolve1", "Revolve", revolve(extent, operation=1))
    check_schema(rec)
    p = rec["properties"]
    assert p["operation"] == "Cut"
    assert p["extent"] == {"type": "TwoSidesAngleExtentDefinition", "angle_one": {"expression": "30 deg", "value": 0.5236},
                           "angle_two": {"expression": "45 deg", "value": 0.7854}}


def test_to_object_record_names_its_target():
    plane = fx.Obj("ConstructionPlane", name="Plane1")
    extent = fx.Obj("ToEntityExtentDefinition", entity=plane, offset=param("0 mm", 0.0), isChained=True, directionHint=None)
    rec = read_feature(4, "Revolve1", "Revolve", revolve(extent))
    check_schema(rec)
    assert rec["properties"]["extent"] == {"type": "ToEntityExtentDefinition", "offset": {"expression": "0 mm", "value": 0.0},
                                           "is_chained": True}
    assert [(k["kind"], k["role"], k.get("name")) for k in rec["picks"]] == [
        ("profile", "profile", None), ("axis", "axis", "Z Axis"), ("plane", "to", "Plane1")]


def test_to_object_direction_hint_is_recorded():
    extent = fx.Obj("ToEntityExtentDefinition", entity=fx.Obj("ConstructionPlane", name="Plane1"), offset=param("0 mm", 0.0),
                    isChained=False, directionHint=fx.P(0, 1, 0))
    rec = read_feature(4, "Revolve1", "Revolve", revolve(extent))
    check_schema(rec)
    assert rec["properties"]["extent"]["direction_hint"] == [0, 1, 0]


def test_participants_of_a_cut_are_picked():
    body = fx.body("Plate", "Base")
    rec = read_feature(4, "Revolve1", "Revolve", revolve(angle(360), operation=1, participantBodies=fx.Coll([body])))
    assert [(k["kind"], k["role"]) for k in rec["picks"]][-1] == ("body", "participant")


def test_surface_revolve_is_flagged():
    p = read_feature(4, "Revolve1", "Revolve", revolve(angle(360), isSolid=False))["properties"]
    assert p["is_solid"] is False


def test_an_edge_and_a_face_can_be_the_axis():
    owner = fx.body()
    for entity, kind in ((fx.edge(owner), "edge"), (fx.face(owner, surface="Cylinder"), "face")):
        rec = read_feature(4, "Revolve1", "Revolve", revolve(angle(360), axis=entity))
        assert [k["kind"] for k in rec["picks"]] == ["profile", kind]
        assert rec["picks"][1]["role"] == "axis"


def test_an_unreadable_extent_is_a_read_error():
    rec = read_feature(4, "Revolve1", "Revolve", revolve(fx.Raises()))
    assert any("extentDefinition" in e for e in rec["properties"]["read_errors"])
    check_schema(rec)


def test_a_dotted_pick_field_follows_the_path_and_skips_a_missing_end():
    plane = fx.Obj("ConstructionPlane", name="Plane1")
    feature = fx.Obj("RevolveFeature", extentDefinition=fx.Obj("ToEntityExtentDefinition", entity=plane))
    picks, unreadable = read_picks(feature, [("extentDefinition.entity", "to")])
    assert [p["name"] for p in picks] == ["Plane1"] and unreadable == []
    angled = fx.Obj("RevolveFeature", extentDefinition=fx.Obj("AngleExtentDefinition"))
    assert read_picks(angled, [("extentDefinition.entity", "to")]) == ([], [])
    with pytest.raises(AttributeError):
        read_picks(fx.Obj("RevolveFeature"), [("extentDefinition.entity", "to")])
