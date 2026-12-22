import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.picks import Unresolved
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm, box_topology
from pattern_support import body_pick, context, feature_pick, mapped, mirror, one_step

COMMAND = "solid.mirror"
BASE = {"name": "Mirror1", "bodies": ["Body1"], "plane": "XY"}


def run(make_bundle, feature, **fields):
    return one_step(context(make_bundle, feature, **fields), "Mirror", COMMAND)


def refused(make_bundle, feature, **fields):
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), "Mirror")
    return str(err.value)


def plane(name, **geometry):
    return dict({"kind": "plane", "token": "p", "name": name, "role": "plane"}, **geometry)


@pytest.mark.parametrize("name", ["XY", "XZ", "YZ"])
def test_origin_plane_is_its_name(make_bundle, name):
    assert run(make_bundle, mirror(plane(name)))["plane"] == name


def test_origin_plane_named_with_the_word_plane(make_bundle):
    assert run(make_bundle, mirror(plane("XZ Plane")))["plane"] == "XZ"


def test_construction_plane_gives_origin_and_normal(make_bundle):
    geometry = {"origin_cm": [0, 0, 1], "normal": [0, 0, 1]}
    feature = mirror(plane("Plane1", origin_cm=[0, 0, 1], normal=[0, 0, 1]), geometry)
    assert run(make_bundle, feature)["plane"] == {"origin": [0, 0, 10], "normal": [0, 0, 1]}


def test_planar_face_gives_its_point(make_bundle):
    box = Box(0, 0, 0, 20, 10, 5)
    session = FakeSession({"Body1": box_mm(box)}, {"Body1": box_topology("Body1", box)})
    face = {"kind": "face", "body_token": "t1", "point_cm": [1.0, 0.5, 0.5], "surface": "PlaneSurfaceType",
            "area_cm2": 2.0, "role": "plane"}
    params = run(make_bundle, mirror(face, {"origin_cm": [0, 0, 0.5], "normal": [0, 0, 1]}), session=session)
    assert params["plane"] == {"face": [10.0, 5.0, 5.0]}


def test_a_face_that_does_not_resolve_is_unresolved(make_bundle):
    box = Box(0, 0, 0, 20, 10, 5)
    session = FakeSession({"Body1": box_mm(box)}, {"Body1": box_topology("Body1", box)})
    face = {"kind": "face", "body_token": "t1", "point_cm": [9.0, 9.0, 9.0], "surface": "PlaneSurfaceType",
            "area_cm2": 2.0, "role": "plane"}
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, mirror(face), session=session), "Mirror")


def test_plane_with_no_name_match_and_no_geometry_does_not_map(make_bundle):
    assert "plane" in refused(make_bundle, mirror(plane("Plane1")))


def test_no_plane_pick_does_not_map(make_bundle):
    feature = mirror()
    feature["picks"] = [body_pick()]
    assert "plane" in refused(make_bundle, feature)


def test_combine_joins_the_copies_and_names_no_bodies(make_bundle):
    result = [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1))]
    params = run(make_bundle, mirror(is_combine=True), result=result)
    assert params["combine"] is True and "body_names" not in params


def test_no_combine_is_not_sent(make_bundle):
    assert "combine" not in run(make_bundle, mirror())


def test_new_bodies_are_named_as_in_fusion(make_bundle):
    result = [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1))]
    ctx = context(make_bundle, mirror(), result=result)
    assert one_step(ctx, "Mirror", COMMAND) == dict(BASE, body_names=["Body2"])
    assert ctx.bodies.sc_name("t2") == "Body2"


def test_features_are_mirrored_by_id(make_bundle):
    feature = mirror(picks=[feature_pick(0, "Extrude1")], entity="Features")
    assert run(make_bundle, feature, built={0: [7, 8]}) == {"name": "Mirror1", "features": ["7", "8"], "plane": "XY"}


def test_a_mirror_of_a_feature_that_did_not_convert_does_not_map(make_bundle):
    message = refused(make_bundle, mirror(picks=[feature_pick(0, "Extrude1")], entity="Features"))
    assert "the input feature Extrude1 did not convert, so SolidCraft has no feature to copy" in message


def test_faces_do_not_map(make_bundle):
    assert "faces" in refused(make_bundle, mirror(entity="Faces"))
