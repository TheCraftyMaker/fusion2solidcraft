import pytest

from fusion2solidcraft.bundle import _load_schema, validate
from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.picks import Unresolved
from face_ops_support import BODY_TOKEN, CORNERS, HOLE_WALL, TOP, edge, hole_topology
from revolve_support import (SC_AXIS_CURVE, angle_extent, axis_curve, context, mapped, revolve_feature,
                             sketch_with_axis, to_entity, two_sides)
from scbundles import profile_pick, user_param
from scfakes import FakeSession
from scshapes import Box, box_cm, box_topology

PROFILE = dict(profile_pick(), role="profile")
RESULT = [box_cm("t9", "Body2", Box(0, 0, 0, 20, 10, 10))]


def with_axis(*axis):
    return [PROFILE, *axis]


def body_context(make_bundle, feature, topology=None):
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession()
    session.topo["Body1"] = topology or box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    return context(make_bundle, feature, RESULT, session=session, bodies=bodies)


def test_one_side_angle_about_a_sketch_line(make_bundle):
    p = mapped(context(make_bundle, revolve_feature(), RESULT))
    assert p == {"name": "Revolve1", "sketch": "Sketch1", "profiles": [0], "exact_regions": True,
                 "axis": SC_AXIS_CURVE, "operation": "new", "angle": "90 deg", "body_name": "Body2"}


def test_record_matches_the_schema():
    feature = revolve_feature()
    assert validate(feature, _load_schema("feature")) == []
    bad = revolve_feature(extent={"type": "AngleExtentDefinition", "angle": "90"})
    assert validate(bad, _load_schema("feature")) != []


def test_full_turn(make_bundle):
    assert mapped(context(make_bundle, revolve_feature(angle_extent("360 deg")), RESULT))["angle"] == "360 deg"


def test_angle_follows_a_parameter(make_bundle):
    feature = revolve_feature(angle_extent("turn"))
    p = mapped(context(make_bundle, feature, RESULT, params=[user_param("turn", "120 deg", 2.0944, "deg")]))
    assert p["angle"] == "turn"


def test_symmetric_angle_is_the_total_angle(make_bundle):
    p = mapped(context(make_bundle, revolve_feature(angle_extent("60 deg", symmetric=True)), RESULT))
    assert p["direction"] == "symmetric" and p["angle"] == "60 deg"


def test_two_sides(make_bundle):
    p = mapped(context(make_bundle, revolve_feature(two_sides()), RESULT))
    assert (p["angle"], p["angle2"]) == ("30 deg", "45 deg") and "direction" not in p


@pytest.mark.parametrize("operation, op", [("Join", "join"), ("Cut", "cut"), ("Intersect", "intersect")])
def test_without_participants_every_touched_body_takes_part(make_bundle, operation, op):
    p = mapped(context(make_bundle, revolve_feature(operation=operation)))
    assert p["operation"] == op and p["all_bodies_touched"] is True and "body_name" not in p


def test_participants_are_the_targets(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    bodies.bind("t2", "Lid")
    part = {"kind": "body", "role": "participant", "token": "t2", "name": "Lid", "component": "Body"}
    p = mapped(context(make_bundle, revolve_feature(operation="Cut", picks=with_axis(axis_curve(), part)), bodies=bodies))
    assert p["targets"] == ["Lid"] and "all_bodies_touched" not in p


def test_a_participant_that_is_not_in_solidcraft_is_unresolved(make_bundle):
    part = {"kind": "body", "role": "participant", "token": "gone", "name": "Ghost", "component": "Body"}
    with pytest.raises(Unresolved):
        MAPPERS["Revolve"](context(make_bundle, revolve_feature(operation="Cut", picks=with_axis(axis_curve(), part))))


@pytest.mark.parametrize("name, axis", [("X Axis", "X"), ("Y Axis", "Y"), ("Z Axis", "Z")])
def test_an_origin_axis_is_a_world_axis(make_bundle, name, axis):
    pick = {"kind": "axis", "role": "axis", "token": "a", "name": name, "origin_cm": [0, 0, 0],
            "direction": [float(axis == "X"), float(axis == "Y"), float(axis == "Z")]}
    p = mapped(context(make_bundle, revolve_feature(picks=with_axis(pick)), RESULT))
    assert p["axis"] == {"type": "world", "axis": axis}


def test_a_construction_axis_goes_by_name(make_bundle):
    pick = {"kind": "axis", "role": "axis", "token": "a", "name": "Axis1", "origin_cm": [1, 0, 0], "direction": [0, 0, 1]}
    assert mapped(context(make_bundle, revolve_feature(picks=with_axis(pick)), RESULT))["axis"] == "Axis1"


def test_a_line_of_another_sketch_names_its_sketch(make_bundle):
    other = sketch_with_axis(2)
    feature = revolve_feature(picks=with_axis(axis_curve(sketch=2)))
    ctx = context(make_bundle, feature, RESULT, extra_sketches={2: other})
    assert mapped(ctx)["axis"] == {"sketch": "Sketch3", "curve": "c2"}


def test_a_straight_edge_is_the_axis(make_bundle):
    feature = revolve_feature(picks=with_axis(edge(CORNERS[0], 1.0, role="axis")))
    assert mapped(body_context(make_bundle, feature))["axis"] == {"edge": [0.0, 10.0, 5.0]}


def test_a_cylinder_face_is_the_axis(make_bundle):
    feature = revolve_feature(picks=with_axis(dict(HOLE_WALL, role="axis")))
    assert mapped(body_context(make_bundle, feature, hole_topology()))["axis"] == {"face": [10.0, 8.0, 5.0]}


def test_a_plane_face_is_no_axis(make_bundle):
    feature = revolve_feature(picks=with_axis(dict(TOP, role="axis")))
    with pytest.raises(NotMapped) as err:
        MAPPERS["Revolve"](body_context(make_bundle, feature))
    assert "axis" in err.value.reason


@pytest.mark.parametrize("picks", [with_axis(), with_axis(axis_curve(), axis_curve(curve="a1"))])
def test_one_axis_is_needed(make_bundle, picks):
    with pytest.raises(NotMapped):
        MAPPERS["Revolve"](context(make_bundle, revolve_feature(picks=picks), RESULT))


def test_an_axis_line_that_solidcraft_did_not_draw_does_not_map(make_bundle):
    with pytest.raises(NotMapped) as err:
        MAPPERS["Revolve"](context(make_bundle, revolve_feature(picks=with_axis(axis_curve(curve="zz"))), RESULT))
    assert "zz" in err.value.reason


def plane_pick(name="Plane1"):
    return {"kind": "plane", "role": "to", "token": "p", "name": name, "origin_cm": [0, 0, 0], "normal": [0, 1, 0]}


def test_to_a_plane(make_bundle):
    feature = revolve_feature(to_entity(), picks=with_axis(axis_curve(), plane_pick()))
    p = mapped(context(make_bundle, feature, RESULT))
    assert p["to"] == {"plane": "Plane1"} and "angle" not in p


def test_to_a_construction_point(make_bundle):
    pick = {"kind": "construct_point", "role": "to", "token": "c", "name": "Point1", "point_cm": [1, 2, 3]}
    p = mapped(context(make_bundle, revolve_feature(to_entity(), picks=with_axis(axis_curve(), pick)), RESULT))
    assert p["to"] == {"construct_point": "Point1"}


def test_to_a_body_face(make_bundle):
    feature = revolve_feature(to_entity(), picks=with_axis(axis_curve(), dict(TOP, role="to")))
    assert mapped(body_context(make_bundle, feature))["to"] == [10.0, 5.0, 10.0]


def test_to_a_vertex(make_bundle):
    vertex = {"kind": "vertex", "role": "to", "token": "v", "body_token": BODY_TOKEN, "point_cm": [0.0, 0.0, 0.0]}
    feature = revolve_feature(to_entity(), picks=with_axis(axis_curve(), vertex))
    assert mapped(body_context(make_bundle, feature))["to"] == [0.0, 0.0, 0.0]


@pytest.mark.parametrize("extent, what", [(to_entity(offset="2 mm", value=0.2), "offset"),
                                          (to_entity(direction_hint=[0, 1, 0]), "direction")])
def test_to_extents_that_solidcraft_cannot_carry(make_bundle, extent, what):
    feature = revolve_feature(extent, picks=with_axis(axis_curve(), plane_pick()))
    with pytest.raises(NotMapped) as err:
        MAPPERS["Revolve"](context(make_bundle, feature, RESULT))
    assert what in err.value.reason


def test_to_without_a_target_does_not_map(make_bundle):
    with pytest.raises(NotMapped):
        MAPPERS["Revolve"](context(make_bundle, revolve_feature(to_entity()), RESULT))


@pytest.mark.parametrize("change", [{"read_errors": ["extentDefinition: RuntimeError"]},
                                    {"unreadable_picks": ["Foo"]}])
def test_an_unreadable_record_does_not_map(make_bundle, change):
    with pytest.raises(NotMapped):
        MAPPERS["Revolve"](context(make_bundle, revolve_feature(**change), RESULT))


@pytest.mark.parametrize("change, word", [({"operation": "NewComponent"}, "operation"),
                                          ({"extent": None}, "extent"),
                                          ({"extent": {"type": "Odd"}}, "Odd"),
                                          ({"operation": 7}, "operation")])
def test_options_with_no_mapping_fall_back(make_bundle, change, word):
    feature = revolve_feature()
    feature["properties"].update(change)
    with pytest.raises(NotMapped) as err:
        MAPPERS["Revolve"](context(make_bundle, feature, RESULT))
    assert word in err.value.reason


def test_a_surface_revolve_uses_surface_revolve(make_bundle):
    feature = revolve_feature(angle_extent("270 deg"), is_solid=False)
    p = mapped(context(make_bundle, feature, RESULT), "surface.revolve")
    assert p == {"name": "Revolve1", "sketch": "Sketch1", "profiles": [0], "exact_regions": True, "axis": SC_AXIS_CURVE,
                 "angle": "270 deg", "body_name": "Body2"}


def test_a_surface_revolve_to_an_object_does_not_map(make_bundle):
    feature = revolve_feature(to_entity(), is_solid=False, picks=with_axis(axis_curve(), plane_pick()))
    with pytest.raises(NotMapped):
        MAPPERS["Revolve"](context(make_bundle, feature, RESULT))


def test_a_profile_from_a_body_face(make_bundle):
    feature = revolve_feature(picks=[dict(TOP, role="profile"), axis_curve()])
    p = mapped(body_context(make_bundle, feature))
    assert p["faces"] == [[10.0, 5.0, 10.0]] and "sketch" not in p


def test_profiles_of_two_sketches_do_not_map(make_bundle):
    other = dict(profile_pick(sketch=2), role="profile")
    feature = revolve_feature(picks=[PROFILE, other, axis_curve()])
    with pytest.raises(NotMapped):
        MAPPERS["Revolve"](context(make_bundle, feature, RESULT, extra_sketches={2: sketch_with_axis(2)}))

