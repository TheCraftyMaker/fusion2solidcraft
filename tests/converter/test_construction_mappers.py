"""Construction planes, axes and points: the recorded definition gives the SolidCraft construct command."""
import pytest

from face_ops_support import BODY_TOKEN, CORNERS, INDEX, TOP, context, edge, expr, feature
from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import against
from scbundles import user_param

LIFT = [user_param("lift", "15 mm", 1.5, "mm")]


def pick(kind, role, **fields):
    return dict({"kind": kind, "role": role}, **fields)


def plane(role, name="XY", normal=(0, 0, 1), origin=(0, 0, 0)):
    return pick("plane", role, name=name, token="p-" + name, origin_cm=list(origin), normal=list(normal))


def axis(role, name="Axis1", direction=(0, 0, 1)):
    return pick("axis", role, name=name, token="a-" + name, origin_cm=[0, 0, 0], direction=list(direction))


def face(role, point=(1.0, 0.5, 1.0)):
    return dict(TOP, role=role, point_cm=list(point))


def edge_at(role, point):
    return dict(edge(point), role=role)


def vertex(role, point):
    return pick("vertex", role, token="v", body_token=BODY_TOKEN, point_cm=list(point))


def cpoint(role, name="Point1", at=(1, 2, 3)):
    return pick("construct_point", role, name=name, token="cp-" + name, point_cm=list(at))


def define(method, picks, expressions=None, values=None, type_="ConstructionPlane"):
    definition = {"type": "%s%sDefinition" % (type_, method), "method": method, "expressions": expressions or {},
                  "values": values or {}}
    return feature(type_, {"definition": definition}, picks)


def run(make_bundle, record, params=LIFT):
    ctx = context(make_bundle, record, params)
    return MAPPERS[record["type"]](ctx)


def steps(make_bundle, record, params=LIFT):
    return [(s["command"], s["params"]) for s in run(make_bundle, record, params)]


def plane_record(method, picks, expressions=None, values=None):
    return define(method, picks, expressions, values)


def test_definition_matches_the_schema(make_bundle):
    record = plane_record("Offset", [plane("planarEntity")], {"offset": expr("lift", 1.5)})
    assert against(record["properties"], "construction_plane_properties") == []
    bad = dict(record["properties"], definition={"method": 3})
    assert against(bad, "construction_plane_properties") != []


@pytest.mark.parametrize("name,normal,offset", [("XY", (0, 0, 1), "lift"), ("XZ", (0, 1, 0), "lift"),
                                                ("XZ", (0, -1, 0), "-(lift)"), ("YZ", (1, 0, 0), "lift"),
                                                ("YZ", (-1, 0, 0), "-(lift)")])
def test_offset_plane_from_an_origin_plane(make_bundle, name, normal, offset):
    record = plane_record("Offset", [plane("planarEntity", name, normal)], {"offset": expr("lift", 1.5)})
    assert steps(make_bundle, record) == [("construct.plane.offset", {"base": name, "offset": offset, "name": "ConstructionPlane1"})]


def test_offset_plane_keeps_a_model_parameter_of_the_item(make_bundle):
    from scbundles import model_param
    record = plane_record("Offset", [plane("planarEntity")], {"offset": expr("d9", 1.5)})
    params = LIFT + [model_param("d9", "lift", 1.5, "mm", (INDEX, "AlongDistance"))]
    (_, p), = steps(make_bundle, record, params)
    assert p["offset"] in ("lift", "(lift)")


@pytest.mark.parametrize("base", [plane("planarEntity", "Plane1", (0, 0, 1)), face("planarEntity"),
                                  plane("planarEntity", "XY bracket", (0, 0, 1))])
def test_offset_from_a_face_or_a_construction_plane_does_not_map(make_bundle, base):
    with pytest.raises(NotMapped, match="no mapping"):
        run(make_bundle, plane_record("Offset", [base], {"offset": expr("5 mm", 0.5)}))


def test_offset_plane_needs_its_expression(make_bundle):
    with pytest.raises(NotMapped, match="offset"):
        run(make_bundle, plane_record("Offset", [plane("planarEntity")]))


def test_angle_plane_about_an_edge(make_bundle):
    record = plane_record("AtAngle", [edge_at("linearEntity", CORNERS[0]), plane("planarEntity", "XY")],
                          {"angle": expr("45 deg", 0.7853981633974483)})
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.plane.at_angle"
    assert p == {"angle": "45 deg", "axis": {"edge": [0.0, 10.0, 5.0]}, "base": "XY", "name": "ConstructionPlane1"}


def test_angle_plane_about_a_construction_axis_with_an_angle_parameter(make_bundle):
    record = plane_record("AtAngle", [axis("linearEntity", "Axis1"), plane("planarEntity", "XZ", (0, -1, 0))],
                          {"angle": expr("tilt", 0.5)})
    (_, p), = steps(make_bundle, record, [user_param("tilt", "30 deg", 0.5236, "deg")])
    assert p["axis"] == "Axis1" and p["angle"] == "tilt" and p["base"] == "XZ"


def test_angle_plane_with_an_angle_of_numbers_only(make_bundle):
    record = plane_record("AtAngle", [axis("linearEntity", "Axis1"), plane("planarEntity", "XY")],
                          {"angle": expr("0.5", 0.5)})
    (_, p), = steps(make_bundle, record)
    assert p["angle"] == "28.647889757 deg"


def test_midplane_of_two_planes(make_bundle):
    record = plane_record("Midplane", [plane("planarEntityOne", "XY"), plane("planarEntityTwo", "Plane1")])
    assert steps(make_bundle, record) == [("construct.plane.midplane",
                                           {"a": "XY", "b": "Plane1", "name": "ConstructionPlane1"})]


def test_two_planes_are_taken_in_the_order_of_their_roles(make_bundle):
    record = plane_record("Midplane", [plane("planarEntityTwo", "Plane1"), plane("planarEntityOne", "XY")])
    (_, p), = steps(make_bundle, record)
    assert (p["a"], p["b"]) == ("XY", "Plane1")


def test_plane_through_two_edges(make_bundle):
    record = plane_record("TwoEdges", [edge_at("linearEntityOne", CORNERS[0]), edge_at("linearEntityTwo", CORNERS[1])])
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.plane.two_edges" and p["a"] == {"edge": [0.0, 10.0, 5.0]}
    assert p["b"] == {"edge": [20.0, 10.0, 5.0]}


def test_plane_through_three_points(make_bundle):
    record = plane_record("ThreePoints", [vertex("pointEntityOne", (0, 0, 0)), vertex("pointEntityTwo", (2, 0, 0)),
                                          cpoint("pointEntityThree")])
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.plane.three_points"
    assert (p["a"], p["b"], p["c"]) == ({"vertex": [0.0, 0.0, 0.0]}, {"vertex": [20.0, 0.0, 0.0]},
                                        {"construct_point": "Point1"})


def test_tangent_plane_to_a_cylinder_face(make_bundle):
    from face_ops_support import HOLE_WALL, hole_topology
    wall = dict(HOLE_WALL, role="tangentFace")
    record = plane_record("Tangent", [wall, plane("planarEntity", "XY")], {"angle": expr("0 deg", 0.0)})
    ctx = context(make_bundle, record, LIFT, topology=hole_topology())
    (step,) = MAPPERS["ConstructionPlane"](ctx)
    assert step["command"] == "construct.plane.tangent" and step["params"]["face"] == {"face": [10.0, 8.0, 5.0]}
    assert step["params"]["reference"] == "XY" and "angle" not in step["params"]


def test_offset_plane_through_a_point(make_bundle):
    record = plane_record("OffsetThroughPoint", [plane("planarEntity", "XY"), vertex("point", (2, 1, 1))])
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.plane.offset" and p["base"] == "XY" and p["through"] == {"vertex": [20.0, 10.0, 10.0]}


def test_plane_along_a_path(make_bundle):
    record = plane_record("DistanceOnPath", [edge_at("pathEntity", CORNERS[0])], {"distance": expr("0.25", 0.25)})
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.plane.along_path" and p["path"] == {"edge": [0.0, 10.0, 5.0]} and p["t"] == 0.25


def test_plane_along_a_path_with_a_distance_outside_zero_to_one_does_not_map(make_bundle):
    record = plane_record("DistanceOnPath", [edge_at("pathEntity", CORNERS[0])], {"distance": expr("3 cm", 3.0)})
    with pytest.raises(NotMapped, match="0 and 1"):
        run(make_bundle, record)


@pytest.mark.parametrize("method", ["ByPlane", "TangentAtPoint", "AtAngleOnCurvedFace", "Path", "Perpendicular", "Mystery"])
def test_plane_methods_without_a_mapping_name_the_method(make_bundle, method):
    with pytest.raises(NotMapped, match=method) as info:
        run(make_bundle, plane_record(method, [plane("planarEntity")]))
    assert info.value.suggestion and info.value.suggestion.startswith("construct.plane")


def test_plane_with_unreadable_picks_does_not_map(make_bundle):
    record = plane_record("Offset", [plane("planarEntity")], {"offset": expr("lift", 1.5)})
    record["properties"]["unreadable_picks"] = ["SketchPoint"]
    with pytest.raises(NotMapped, match="could not read"):
        run(make_bundle, record)


def test_plane_with_read_errors_does_not_map(make_bundle):
    record = plane_record("Offset", [plane("planarEntity")], {"offset": expr("lift", 1.5)})
    record["properties"]["read_errors"] = ["offset: RuntimeError"]
    with pytest.raises(NotMapped, match="could not read"):
        run(make_bundle, record)


def test_axis_through_an_edge(make_bundle):
    record = define("Edge", [edge_at("edgeEntity", CORNERS[0])], type_="ConstructionAxis")
    assert steps(make_bundle, record) == [("construct.axis.edge", {"edge": {"edge": [0.0, 10.0, 5.0]},
                                                                    "name": "ConstructionAxis1"})]


def test_axis_through_a_curved_edge_does_not_map(make_bundle):
    pick_ = dict(edge_at("edgeEntity", CORNERS[0]), curve="Circle3D")
    with pytest.raises(NotMapped, match="curved edge"):
        run(make_bundle, define("Edge", [pick_], type_="ConstructionAxis"))


def test_axis_through_two_points(make_bundle):
    record = define("TwoPoint", [cpoint("pointEntityTwo", "P2"), vertex("pointEntityOne", (0, 0, 0))],
                    type_="ConstructionAxis")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.axis.two_points" and p["a"] == {"vertex": [0.0, 0.0, 0.0]}
    assert p["b"] == {"construct_point": "P2"}


def test_axis_through_two_planes(make_bundle):
    record = define("TwoPlane", [plane("planarEntityOne", "XY"), plane("planarEntityTwo", "XZ")], type_="ConstructionAxis")
    assert steps(make_bundle, record)[0][0] == "construct.axis.two_planes"


def test_axis_through_a_cylinder_face(make_bundle):
    from face_ops_support import HOLE_WALL, hole_topology
    record = define("CircularFace", [dict(HOLE_WALL, role="circularFace")], type_="ConstructionAxis")
    (step,) = MAPPERS["ConstructionAxis"](context(make_bundle, record, LIFT, topology=hole_topology()))
    assert step["command"] == "construct.axis.through_cylinder" and step["params"]["face"] == {"face": [10.0, 8.0, 5.0]}


def test_axis_normal_to_a_face_at_a_point(make_bundle):
    record = define("PerpendicularAtPoint", [face("face"), vertex("point", (0, 0, 1))], type_="ConstructionAxis")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.axis.normal_to_face" and p["face"] == {"face": [10.0, 5.0, 10.0]}
    assert p["point"] == {"vertex": [0.0, 0.0, 10.0]}


@pytest.mark.parametrize("method", ["ByLine", "Mystery"])
def test_axis_methods_without_a_mapping(make_bundle, method):
    with pytest.raises(NotMapped, match=method):
        run(make_bundle, define(method, [axis("edge")], type_="ConstructionAxis"))


def test_point_through_two_edges(make_bundle):
    record = define("TwoEdges", [edge_at("edgeOne", CORNERS[0]), edge_at("edgeTwo", CORNERS[1])],
                    type_="ConstructionPoint")
    assert steps(make_bundle, record)[0][0] == "construct.point.two_edges"


def test_point_through_three_planes(make_bundle):
    record = define("ThreePlanes", [plane("planeOne", "XY"), plane("planeTwo", "XZ"), plane("planeThree", "YZ")],
                    type_="ConstructionPoint")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.point.three_planes" and (p["a"], p["b"], p["c"]) == ("XY", "XZ", "YZ")


def test_point_at_an_edge_and_a_plane(make_bundle):
    record = define("EdgePlane", [plane("plane", "XY"), edge_at("edge", CORNERS[0])], type_="ConstructionPoint")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.point.edge_plane" and p["plane"] == "XY" and p["edge"] == {"edge": [0.0, 10.0, 5.0]}


def test_point_at_a_center(make_bundle):
    record = define("Center", [edge_at("circularEntity", CORNERS[0])], type_="ConstructionPoint")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.point.center" and p["of"] == {"edge": [0.0, 10.0, 5.0]}


def test_point_at_a_vertex(make_bundle):
    record = define("Point", [vertex("pointEntity", (0, 0, 1))], type_="ConstructionPoint")
    assert steps(make_bundle, record) == [("construct.point.vertex", {"point": {"vertex": [0.0, 0.0, 10.0]},
                                                                      "name": "ConstructionPoint1"})]


def test_point_on_a_path(make_bundle):
    record = define("DistanceOnPath", [edge_at("pathEntity", CORNERS[0])], {"distance": expr("0.5", 0.5)},
                    type_="ConstructionPoint")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.point.along_path" and p["t"] == 0.5


def test_a_vertex_that_the_body_does_not_have_does_not_resolve(make_bundle):
    record = define("Point", [vertex("point", (3, 3, 3))], type_="ConstructionPoint")
    with pytest.raises(Exception, match="no vertex"):
        run(make_bundle, record)


@pytest.mark.parametrize("method", ["Path", "Mystery"])
def test_point_methods_without_a_mapping(make_bundle, method):
    with pytest.raises(NotMapped, match=method):
        run(make_bundle, define(method, [], type_="ConstructionPoint"))


def test_a_wrong_number_of_entities_does_not_map(make_bundle):
    record = plane_record("Midplane", [plane("planarEntityOne", "XY")])
    with pytest.raises(NotMapped, match="2"):
        run(make_bundle, record)


@pytest.mark.parametrize("kind,name", [("ConstructionAxis", "construction_axis_properties"),
                                       ("ConstructionPoint", "construction_point_properties")])
def test_axis_and_point_have_a_schema_branch(kind, name):
    from fusion2solidcraft.bundle import _load_schema
    branches = [b for b in _load_schema("feature")["anyOf"] if b.get("properties", {}).get("type") == {"enum": [kind]}]
    assert branches and branches[0]["properties"]["properties"] == {"$ref": "#/definitions/" + name}


def test_axis_normal_to_a_face_at_a_point_that_is_not_a_vertex(make_bundle):
    record = define("PerpendicularAtPoint", [face("face"), pick("point", "point", point_cm=[0.5, 0.5, 1.0])],
                    type_="ConstructionAxis")
    (cmd, p), = steps(make_bundle, record)
    assert cmd == "construct.axis.normal_to_face" and p["point"] == {"point": [5.0, 5.0, 10.0]}
