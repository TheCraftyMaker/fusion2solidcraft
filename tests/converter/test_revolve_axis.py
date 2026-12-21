import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from face_ops_support import BODY_TOKEN, CORNERS, HOLE_WALL, TOP, edge, hole_topology
from revolve_support import RESULT, body_context, with_axis
from revolve_support import (axis_curve, context, mapped, plane_pick, revolve_feature,
                             sketch_with_axis, to_entity)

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
