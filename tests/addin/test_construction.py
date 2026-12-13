"""The definition of a construction plane, axis or point, read from the definition object of the item."""
import fusion as fx
import pytest
from feature_support import check_schema, param
from fusion_bundle_export.export_construction import read_construction
from fusion_bundle_export.export_features import read_feature
from fusion_bundle_export.feature_properties import Reader

BODY = fx.body("Body1")


def plane(name, origin=(0, 0, 0), normal=(0, 0, 1)):
    geometry = fx.Obj("Plane", origin=fx.P(*origin), normal=fx.P(*normal))
    return fx.Obj("ConstructionPlane", name=name, geometry=geometry)


def axis(name, origin=(0, 0, 0), direction=(0, 0, 1)):
    geometry = fx.Obj("InfiniteLine3D", origin=fx.P(*origin), direction=fx.P(*direction))
    return fx.Obj("ConstructionAxis", name=name, geometry=geometry)


def construction_point(name, at=(1, 2, 3)):
    return fx.Obj("ConstructionPoint", name=name, geometry=fx.P(*at))


def vertex(at):
    return fx.Obj("BRepVertex", body=BODY, geometry=fx.P(*at))


def definition(kind, **attrs):
    return fx.Obj(kind, **attrs)


def record(kind, item_type, **attrs):
    entity = fx.Obj(item_type, name="C1", definition=definition(kind, **attrs))
    return read_feature(4, "C1", item_type, entity)


def roles(rec):
    return {p["role"]: p["kind"] for p in rec["picks"]}


def test_offset_plane_records_its_base_plane_and_its_expression():
    rec = record("ConstructionPlaneOffsetDefinition", "ConstructionPlane",
                 planarEntity=plane("XY"), offset=param("lift", 1.5))
    assert rec["properties"]["definition"] == {
        "type": "ConstructionPlaneOffsetDefinition", "method": "Offset",
        "expressions": {"offset": {"expression": "lift", "value": 1.5}}, "values": {}}
    pick = rec["picks"][0]
    assert (pick["kind"], pick["role"], pick["name"]) == ("plane", "planarEntity", "XY")
    assert pick["origin_cm"] == [0, 0, 0] and pick["normal"] == [0, 0, 1]
    check_schema(rec)


def test_offset_plane_on_a_face_records_a_face_pick():
    face = fx.face(BODY, point=(1, 1, 2), area=4.0)
    rec = record("ConstructionPlaneOffsetDefinition", "ConstructionPlane", planarEntity=face, offset=param("1 mm", 0.1))
    assert roles(rec) == {"planarEntity": "face"}
    assert rec["picks"][0]["point_cm"] == [1, 1, 2]
    check_schema(rec)


def test_angle_plane_records_the_line_the_plane_and_the_angle():
    rec = record("ConstructionPlaneAtAngleDefinition", "ConstructionPlane", linearEntity=fx.edge(BODY),
                 planarEntity=plane("XZ"), angle=param("45 deg", 0.785))
    assert rec["properties"]["definition"]["method"] == "AtAngle"
    assert roles(rec) == {"linearEntity": "edge", "planarEntity": "plane"}
    assert rec["properties"]["definition"]["expressions"]["angle"]["expression"] == "45 deg"
    check_schema(rec)


@pytest.mark.parametrize("kind,method,attrs,expected", [
    ("ConstructionPlaneMidplaneDefinition", "Midplane",
     {"planarEntityOne": plane("XY"), "planarEntityTwo": plane("XZ")},
     {"planarEntityOne": "plane", "planarEntityTwo": "plane"}),
    ("ConstructionPlaneTwoEdgesDefinition", "TwoEdges",
     {"linearEntityOne": fx.edge(BODY), "linearEntityTwo": fx.edge(BODY)},
     {"linearEntityOne": "edge", "linearEntityTwo": "edge"}),
    ("ConstructionPlaneThreePointsDefinition", "ThreePoints",
     {"pointEntityOne": vertex((0, 0, 0)), "pointEntityTwo": vertex((1, 0, 0)), "pointEntityThree": vertex((0, 1, 0))},
     {"pointEntityOne": "vertex", "pointEntityTwo": "vertex", "pointEntityThree": "vertex"}),
])
def test_plane_methods_with_entities_only(kind, method, attrs, expected):
    rec = record(kind, "ConstructionPlane", **attrs)
    assert rec["properties"]["definition"]["method"] == method
    assert roles(rec) == expected
    check_schema(rec)


def test_plane_on_a_path_records_the_curve_and_the_distance():
    rec = record("ConstructionPlaneDistanceOnPathDefinition", "ConstructionPlane",
                 pathEntity=fx.edge(BODY), distance=param("0.25", 0.25))
    assert rec["properties"]["definition"]["method"] == "DistanceOnPath"
    assert roles(rec) == {"pathEntity": "edge"}
    assert rec["properties"]["definition"]["expressions"]["distance"]["value"] == 0.25


@pytest.mark.parametrize("kind,method,attrs,expected", [
    ("ConstructionAxisEdgeDefinition", "Edge", {"edgeEntity": fx.edge(BODY)}, {"edgeEntity": "edge"}),
    ("ConstructionAxisTwoPointDefinition", "TwoPoint",
     {"pointEntityOne": vertex((0, 0, 0)), "pointEntityTwo": construction_point("P1")},
     {"pointEntityOne": "vertex", "pointEntityTwo": "construct_point"}),
    ("ConstructionAxisTwoPlaneDefinition", "TwoPlane",
     {"planarEntityOne": plane("XY"), "planarEntityTwo": plane("XZ")},
     {"planarEntityOne": "plane", "planarEntityTwo": "plane"}),
    ("ConstructionAxisCircularFaceDefinition", "CircularFace", {"circularFace": fx.face(BODY, surface="Cylinder")},
     {"circularFace": "face"}),
    ("ConstructionAxisPerpendicularAtPointDefinition", "PerpendicularAtPoint",
     {"face": fx.face(BODY), "point": vertex((1, 1, 1))}, {"face": "face", "point": "vertex"}),
    ("ConstructionAxisNormalToFaceAtPointDefinition", "NormalToFaceAtPoint",
     {"face": fx.face(BODY), "pointEntity": vertex((1, 1, 1))}, {"face": "face", "pointEntity": "vertex"}),
])
def test_axis_methods(kind, method, attrs, expected):
    rec = record(kind, "ConstructionAxis", **attrs)
    assert rec["properties"]["definition"]["method"] == method
    assert roles(rec) == expected
    check_schema(rec)


@pytest.mark.parametrize("kind,method,attrs,expected", [
    ("ConstructionPointTwoEdgesDefinition", "TwoEdges", {"edgeOne": fx.edge(BODY), "edgeTwo": fx.edge(BODY)},
     {"edgeOne": "edge", "edgeTwo": "edge"}),
    ("ConstructionPointThreePlanesDefinition", "ThreePlanes",
     {"planeOne": plane("XY"), "planeTwo": plane("XZ"), "planeThree": plane("YZ")},
     {"planeOne": "plane", "planeTwo": "plane", "planeThree": "plane"}),
    ("ConstructionPointEdgePlaneDefinition", "EdgePlane", {"edge": fx.edge(BODY), "plane": plane("XY")},
     {"edge": "edge", "plane": "plane"}),
    ("ConstructionPointCenterDefinition", "Center", {"circularEntity": fx.edge(BODY, curve="Circle3D")},
     {"circularEntity": "edge"}),
    ("ConstructionPointPointDefinition", "Point", {"pointEntity": vertex((1, 2, 3))}, {"pointEntity": "vertex"}),
])
def test_point_methods(kind, method, attrs, expected):
    rec = record(kind, "ConstructionPoint", **attrs)
    assert rec["properties"]["definition"]["method"] == method
    assert roles(rec) == expected
    check_schema(rec)


def test_pick_records_of_axis_and_point_entities():
    rec = record("ConstructionAxisTwoPointDefinition", "ConstructionAxis",
                 pointEntityOne=construction_point("P1", (1, 2, 3)), pointEntityTwo=vertex((4, 5, 6)))
    by_role = {p["role"]: p for p in rec["picks"]}
    assert by_role["pointEntityOne"]["name"] == "P1" and by_role["pointEntityOne"]["point_cm"] == [1, 2, 3]
    assert by_role["pointEntityTwo"]["point_cm"] == [4, 5, 6] and by_role["pointEntityTwo"]["body_token"] == BODY.entityToken
    axis_rec = record("ConstructionPlaneAtAngleDefinition", "ConstructionPlane", linearEntity=axis("Axis1", (0, 0, 0), (1, 0, 0)),
                      planarEntity=plane("XY"))
    pick = {p["role"]: p for p in axis_rec["picks"]}["linearEntity"]
    assert (pick["kind"], pick["name"], pick["direction"]) == ("axis", "Axis1", [1, 0, 0])


def test_a_collection_of_entities_gives_one_pick_for_each_entity():
    rec = record("ConstructionPointPathDefinition", "ConstructionPoint",
                 points=fx.Coll([vertex((0, 0, 0)), vertex((1, 0, 0))]))
    assert [p["role"] for p in rec["picks"]] == ["points", "points"]


def test_the_parent_of_a_definition_is_not_a_pick():
    rec = record("ConstructionPlaneOffsetDefinition", "ConstructionPlane", planarEntity=plane("XY"),
                 offset=param("1 mm", 0.1), parentConstructionPlane=plane("Plane1"))
    assert roles(rec) == {"planarEntity": "plane"} and "unreadable_picks" not in rec["properties"]


def test_values_that_are_not_expressions_are_kept():
    rec = record("ConstructionPlaneTangentDefinition", "ConstructionPlane", tangentFace=fx.face(BODY, surface="Cylinder"),
                 angle=param("0 deg", 0.0), isOpposite=True, count=2)
    assert rec["properties"]["definition"]["values"] == {"isOpposite": True, "count": 2}


def test_an_attribute_that_does_not_read_is_recorded_as_an_error():
    rec = record("ConstructionPlaneOffsetDefinition", "ConstructionPlane", planarEntity=plane("XY"),
                 offset=fx.Raises())
    assert "offset: RuntimeError" in rec["properties"]["read_errors"]
    assert rec["picks"][0]["name"] == "XY"


def test_a_collection_that_does_not_read_is_recorded_as_an_error():
    class Broken(fx.Coll):
        def item(self, i):
            raise RuntimeError("invalid")
    rec = record("ConstructionPointCenterDefinition", "ConstructionPoint", circularEntity=Broken([None]))
    assert rec["properties"]["read_errors"] == ["circularEntity: RuntimeError"]


def test_an_entity_with_no_record_kind_is_listed_as_unreadable():
    rec = record("ConstructionPlaneOffsetDefinition", "ConstructionPlane", planarEntity=fx.Obj("Weird"),
                 offset=param("1", 1.0))
    assert rec["properties"]["unreadable_picks"] == ["Weird"]


def test_an_item_with_no_definition_keeps_an_empty_record():
    entity = fx.Obj("ConstructionPlane", name="P", definition=fx.Raises())
    rec = read_feature(0, "P", "ConstructionPlane", entity)
    assert "definition" not in rec["properties"]
    assert rec["properties"]["read_errors"] == ["definition: RuntimeError"]


def test_the_reader_returns_properties_picks_and_unreadable():
    props, picks, unreadable = read_construction(Reader(), fx.Obj(
        "ConstructionPoint", definition=definition("ConstructionPointPointDefinition", pointEntity=vertex((1, 2, 3)))))
    assert props["definition"]["method"] == "Point" and len(picks) == 1 and unreadable == []


def test_a_point3d_property_gives_a_point_pick():
    rec = record("ConstructionAxisPerpendicularAtPointDefinition", "ConstructionAxis", face=fx.face(BODY),
                 point=fx.Obj("Point3D", x=1.0, y=2.0, z=3.0))
    assert roles(rec) == {"face": "face", "point": "point"}
    assert {p["role"]: p for p in rec["picks"]}["point"]["point_cm"] == [1.0, 2.0, 3.0]
    assert "unreadable_picks" not in rec["properties"]
    check_schema(rec)
