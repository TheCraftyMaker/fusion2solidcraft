"""Sweep to solid.sweep: the guide rail, the profile, the operation and the options that fall back."""
import pytest

from fusion2solidcraft.context import BodyMap
from face_ops_support import BODY_TOKEN
from scbundles import profile_pick
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm, box_topology
from sweep_support import curve, expr, params, refused, sweep


def test_guide_rail(make_bundle):
    p = params(make_bundle, sweep(guide_rail=[curve(2, "c0"), curve(2, "c1")], orientation="Parallel",
                                  twist_angle=expr("30 deg", 0.5236), taper_angle=expr("5 deg", 0.0873)))
    assert p["rails"] == [{"sketch": 19, "curves": ["r1", "r2"]}]
    assert not {"orientation", "twist", "scale", "rail_fit"} & set(p)


def test_stretch_rail(make_bundle):
    assert params(make_bundle, sweep(guide_rail=[curve(2)], profile_scaling="Stretch"))["rail_fit"] == "stretch"


@pytest.mark.parametrize("over, word", [
    (dict(profile_scaling="NoScaling"), "scaling"),
    (dict(profile_scaling=7), "profile scaling"),
    (dict(direction_flipped=True), "flipped"),
    (dict(guide_rail=[{"kind": "edge", "body_token": "t1"}]), "sketch curves"),
])
def test_rail_options_that_fall_back(make_bundle, over, word):
    assert word in refused(make_bundle, sweep(**dict({"guide_rail": [curve(2)]}, **over)))


def test_guide_surface_falls_back(make_bundle):
    assert "guide surface" in refused(make_bundle, sweep(guide_surfaces=1))


def test_surface_sweep_falls_back(make_bundle):
    assert "surface" in refused(make_bundle, sweep(is_solid=False))


def test_new_component_falls_back(make_bundle):
    assert "NewComponent" in refused(make_bundle, sweep(operation="NewComponent"))


@pytest.mark.parametrize("field", ["operation", "is_solid", "orientation", "distance_one", "path", "guide_surfaces"])
def test_a_missing_value_falls_back(make_bundle, field):
    refused(make_bundle, sweep(**{field: None}))


def test_read_errors_fall_back(make_bundle):
    assert "guideRail" in refused(make_bundle, sweep(read_errors=["guideRail: RuntimeError"]))


def test_unknown_orientation_falls_back(make_bundle):
    assert "orientation" in refused(make_bundle, sweep(orientation=9))


def test_two_profile_faces_fall_back(make_bundle):
    face = {"kind": "face", "role": "profile", "body_token": BODY_TOKEN}
    assert "one face" in refused(make_bundle, sweep(picks=[face, dict(face)]))


def test_face_profile_goes_as_face(make_bundle):
    box = Box(0, 0, 0, 20, 10, 10)
    session = FakeSession({"Body1": box_mm(box)}, {"Body1": box_topology("Body1", box)})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    face = {"kind": "face", "role": "profile", "body_token": BODY_TOKEN, "point_cm": [1.0, 0.5, 1.0], "surface": "Plane",
            "area_cm2": 2.0}
    p = params(make_bundle, sweep(picks=[face]), session=session, bodies=bodies)
    assert p["face"] == [10.0, 5.0, 10.0] and p["face_body"] == "Body1" and "sketch" not in p


def test_cut_names_its_targets(make_bundle):
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    target = {"kind": "body", "role": "participant", "token": BODY_TOKEN, "name": "Body1"}
    p = params(make_bundle, sweep(picks=[profile_pick(), target], operation="Cut"), bodies=bodies)
    assert (p["operation"], p["targets"]) == ("cut", ["Body1"])


def test_new_body_gets_the_fusion_name(make_bundle):
    result = [box_cm("t9", "Body2", Box(0, 0, 0, 1, 1, 1))]
    assert params(make_bundle, sweep(), result=result)["body_name"] == "Body2"


def test_a_curve_without_a_solidcraft_id_falls_back(make_bundle):
    assert "c9" in refused(make_bundle, sweep(path=[curve(1, "c9")]))


def test_curves_and_edges_together_fall_back(make_bundle):
    assert "edges" in refused(make_bundle, sweep(path=[curve(), {"kind": "edge", "body_token": "t1"}]))
