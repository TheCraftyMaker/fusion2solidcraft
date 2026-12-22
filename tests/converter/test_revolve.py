import pytest

from fusion2solidcraft.bundle import _load_schema, validate
from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.picks import Unresolved
from face_ops_support import TOP
from revolve_support import PROFILE, RESULT, body_context, with_axis
from revolve_support import (SC_AXIS_CURVE, angle_extent, axis_curve, context, mapped, plane_pick, revolve_feature,
                             sketch_with_axis, to_entity, two_sides)
from scbundles import profile_pick, user_param

def test_one_side_angle_about_a_sketch_line(make_bundle):
    p = mapped(context(make_bundle, revolve_feature(), RESULT))
    assert p == {"name": "Revolve1", "sketch": "Sketch1", "profiles": [0], "exact_regions": True,
                 "axis": SC_AXIS_CURVE, "operation": "new", "angle": "90 deg", "body_name": "Body2"}


def test_record_matches_the_schema():
    feature = revolve_feature()
    assert validate(feature, _load_schema("feature")) == []
    bad = revolve_feature(extent={"type": "AngleExtentDefinition", "angle": "90"})
    assert validate(bad, _load_schema("feature")) != []


def test_a_record_of_an_old_add_in_is_valid_and_falls_back(make_bundle):
    feature = revolve_feature()
    feature["properties"] = {}
    assert validate(feature, _load_schema("feature")) == []
    with pytest.raises(NotMapped):
        MAPPERS["Revolve"](context(make_bundle, feature, RESULT))


def test_full_turn(make_bundle):
    assert mapped(context(make_bundle, revolve_feature(angle_extent("360 deg")), RESULT))["angle"] == "360 deg"


def test_angle_follows_a_parameter(make_bundle):
    feature = revolve_feature(angle_extent("turn"))
    p = mapped(context(make_bundle, feature, RESULT, params=[user_param("turn", "120 deg", 2.0944, "deg")]))
    assert p["angle"] == "turn"


def test_symmetric_angle_is_doubled_for_solidcraft(make_bundle):
    p = mapped(context(make_bundle, revolve_feature(angle_extent("60 deg", symmetric=True)), RESULT))
    assert p["direction"] == "symmetric" and p["angle"] == "2 * (60 deg)"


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

