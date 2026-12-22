"""The extrude to and from an entity, and the taper."""
import pytest

from scbundles import Extent, extrude_feature, profile_pick
from extrude_support import UP, DOWN, angle, from_start, pick, plane_pick, refused, steps, to_extent


# to and from an entity

@pytest.mark.parametrize("normal, offset, expected", [
    (UP, 0.2, "2 mm"),        # the face looks away from the profile, so a positive offset goes past it
    (UP, -0.2, "-2 mm"),
    (DOWN, 0.2, "-(2 mm)"),   # the face looks at the profile, so a positive offset stops short of it
    (DOWN, -0.2, "-(-2 mm)"),
])
def test_the_offset_of_a_to_extent_follows_the_normal_of_the_target(make_bundle, normal, offset, expected):
    feature = extrude_feature(1, "Extrude1", extent_one=to_extent([0, 0, 1.0], normal, offset),
                              picks=[profile_pick(), plane_pick()])
    p = steps(make_bundle, feature)[0]["params"]
    assert p["to"] == {"plane": "Stop"} and p["to_offset"] == expected and "distance" not in p


def test_a_to_extent_down_to_a_plane_that_looks_up_has_a_negated_offset(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent_one=to_extent([0, 0, -2.0], UP, 0.2),
                              picks=[profile_pick(), plane_pick()])
    assert steps(make_bundle, feature)[0]["params"]["to_offset"] == "-(2 mm)"


def test_a_to_extent_without_offset_sends_no_to_offset(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent_one=to_extent([0, 0, 1.0]),
                              picks=[profile_pick(), pick("vertex", "to", point_cm=[0.0, 3.0, 1.4])])
    p = steps(make_bundle, feature)[0]["params"]
    assert p["to"] == [0.0, 30.0, 14.0] and "to_offset" not in p


def test_each_side_of_two_to_extents_has_its_own_target(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent=Extent("TwoSides", two=("3 mm", 0.3)),
                              extent_one=to_extent([0, 0, 2.0], UP), taper_angle_two=angle(0),
                              extent_two=to_extent([0, 0, -1.0], UP, 0.1),
                              picks=[profile_pick(), plane_pick("to", "High"), plane_pick("to2", "Low")])
    p = steps(make_bundle, feature)[0]["params"]
    assert (p["to"], p["to2"], p["to_offset2"]) == ({"plane": "High"}, {"plane": "Low"}, "-(1 mm)")


@pytest.mark.parametrize("picks, extent, word", [
    ([profile_pick(), pick("body", "to", token="t", name="Top")], to_extent([0, 0, 1.0]), "body"),
    ([profile_pick(), plane_pick()], to_extent([0, 0, 1.0], UP, minimum=False), "far side"),
    ([profile_pick()], to_extent([0, 0, 1.0], UP), "0 targets"),
    ([profile_pick(), pick("vertex", "to", point_cm=[0, 0, 1])], to_extent([0, 0, 1.0], None, 0.2), "offset"),
])
def test_a_to_extent_that_solidcraft_cannot_take_is_refused(make_bundle, picks, extent, word):
    assert word in refused(make_bundle, extrude_feature(1, "Extrude1", extent_one=extent, picks=picks))


@pytest.mark.parametrize("normal, offset, expected", [(UP, 0.2, "2 mm"), (DOWN, 0.1, "-(1 mm)"), (UP, -0.2, "-2 mm")])
def test_a_from_start_offsets_along_the_normal_of_the_entity(make_bundle, normal, offset, expected):
    feature = extrude_feature(1, "Extrude1", start_extent=from_start(normal, offset),
                              picks=[profile_pick(), plane_pick("from")])
    p = steps(make_bundle, feature)[0]["params"]
    assert (p["from"], p["start_offset"], p["distance"]) == ({"plane": "Stop"}, expected, "5 mm")


def test_a_from_start_without_offset_sends_no_start_offset(make_bundle):
    feature = extrude_feature(1, "Extrude1", start_extent=from_start(UP, 0.0),
                              picks=[profile_pick(), plane_pick("from")])
    assert "start_offset" not in steps(make_bundle, feature)[0]["params"]


# taper

@pytest.mark.parametrize("degrees", [10, -10])
def test_a_taper_keeps_its_sign(make_bundle, degrees):
    p = steps(make_bundle, extrude_feature(1, "Extrude1", taper_angle_one=angle(degrees)))[0]["params"]
    assert p["taper"] == "%g deg" % degrees and "taper2" not in p


def test_no_taper_sends_no_taper(make_bundle):
    assert "taper" not in steps(make_bundle, extrude_feature(1, "Extrude1"))[0]["params"]


@pytest.mark.parametrize("first, second", [(10, -5), (0, 5), (10, 0)])
def test_two_sides_send_both_tapers_also_a_zero_one(make_bundle, first, second):
    """SolidCraft's taper2 defaults to taper, so a zero second angle is sent too."""
    feature = extrude_feature(1, "Extrude1", extent=Extent("TwoSides", two=("3 mm", 0.3)),
                              taper_angle_one=angle(first), taper_angle_two=angle(second))
    p = steps(make_bundle, feature)[0]["params"]
    assert (p["taper"], p["taper2"]) == ("%g deg" % first, "%g deg" % second)
