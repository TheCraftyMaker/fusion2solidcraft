"""The thin and the surface extrude."""
import pytest

from scbundles import Extent, extrude_feature, profile_pick, rect_sketch
from extrude_support import UP, angle, from_start, plane_pick, refused, steps, thin


# thin

@pytest.mark.parametrize("location, side", [("Side1", "inside"), ("Center", "center"), ("Side2", "outside")])
def test_a_thin_wall_location_is_a_side(make_bundle, location, side):
    p = steps(make_bundle, extrude_feature(1, "Extrude1", **thin(location)))[0]["params"]
    assert (p["thin"], p["thickness"], p["side"], p["distance"]) == (True, "1 mm", side, "5 mm")


def two_sided_thin(**extra):
    base = thin("Side2", thin_wall_location_two="Side2", thin_wall_thickness_two={"expression": "1 mm", "value": 0.1})
    base.update(extra)
    return extrude_feature(1, "Extrude1", extent=Extent("TwoSides", two=("3 mm", 0.3)), taper_angle_two=angle(0), **base)


def test_a_two_sided_thin_extrude_with_one_wall_converts(make_bundle):
    p = steps(make_bundle, two_sided_thin())[0]["params"]
    assert (p["side"], p["thickness"], p["distance2"]) == ("outside", "1 mm", "3 mm")


@pytest.mark.parametrize("extra", [{"thin_wall_location_two": "Side1"},
                                   {"thin_wall_thickness_two": {"expression": "2 mm", "value": 0.2}}])
def test_a_thin_extrude_with_two_walls_is_refused(make_bundle, extra):
    assert "two walls" in refused(make_bundle, two_sided_thin(**extra))


def test_a_thin_extrude_without_a_location_is_refused(make_bundle):
    assert "location" in refused(make_bundle, extrude_feature(1, "Extrude1", **thin(None)))


def open_curve_sketch():
    return rect_sketch(0)


def curve_pick(curve="l0"):
    return {"kind": "sketch_curve", "sketch_index": 0, "curve_id": curve, "point": [1.0, 0.0, 0.0], "role": "profile"}


REFS = {0: (7, {"l0": "c1", "l1": "c2"})}


def test_an_open_thin_profile_is_sent_as_curves(make_bundle):
    feature = extrude_feature(1, "Extrude1", picks=[curve_pick("l0"), curve_pick("l1")], **thin("Center"))
    p = steps(make_bundle, feature, sketch_refs=REFS)[0]["params"]
    assert (p["sketch"], p["curves"], p["side"]) == ("Sketch1", ["c1", "c2"], "center")
    assert "profiles" not in p


def test_a_curve_that_solidcraft_did_not_draw_is_refused(make_bundle):
    feature = extrude_feature(1, "Extrude1", picks=[curve_pick("l3")], **thin("Center"))
    assert "did not draw" in refused(make_bundle, feature, sketch_refs=REFS)


def test_a_solid_extrude_of_curves_is_refused(make_bundle):
    feature = extrude_feature(1, "Extrude1", picks=[curve_pick("l0")])
    assert "not a text" in refused(make_bundle, feature, sketch_refs=REFS)


# surface

def test_a_surface_extrude_uses_surface_extrude(make_bundle):
    feature = extrude_feature(1, "Extrude1", is_solid=False)
    step, = steps(make_bundle, feature)
    assert step["command"] == "surface.extrude"
    p = step["params"]
    assert p["distance"] == "5 mm" and "operation" not in p and p["body_name"] == "Body1"


def test_a_surface_extrude_of_an_open_profile_is_sent_as_curves(make_bundle):
    feature = extrude_feature(1, "Extrude1", is_solid=False, picks=[curve_pick("l0")])
    step, = steps(make_bundle, feature, sketch_refs=REFS)
    assert (step["command"], step["params"]["curves"]) == ("surface.extrude", ["c1"])


@pytest.mark.parametrize("change, word", [
    ({"operation": "Join"}, "operation Join"),
    ({"extent_one": {"type": "AllExtentDefinition", "direction": "Positive"}}, "through"),
    ({"start_extent": from_start(UP, 0.0)}, "start"),
])
def test_surface_options_that_solidcraft_has_no_command_for_are_refused(make_bundle, change, word):
    feature = extrude_feature(1, "Extrude1", is_solid=False, picks=[profile_pick(), plane_pick("from")], **change)
    assert word in refused(make_bundle, feature)


@pytest.mark.parametrize("location", ["Side1", "Side2"])
def test_a_thin_wall_on_one_side_of_a_profile_with_holes_is_refused(make_bundle, location):
    """SolidCraft walls each loop towards its own inside or outside, and Fusion towards the material or away from it."""
    feature = extrude_feature(1, "Extrude1", **thin(location, thin_profile_has_holes=True))
    assert "holes" in refused(make_bundle, feature)


def test_a_centred_thin_wall_on_a_profile_with_holes_converts(make_bundle):
    feature = extrude_feature(1, "Extrude1", **thin("Center", thin_profile_has_holes=True))
    assert steps(make_bundle, feature)[0]["params"]["side"] == "center"
