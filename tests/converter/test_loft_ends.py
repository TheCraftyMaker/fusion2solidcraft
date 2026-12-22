"""The Loft mapper: end conditions."""
import math

import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from loft_support import (FREE, context, curve, direction, loft_feature, mapped, profile, section, weighted)


def refused(make_bundle, feature, match, **kw):
    with pytest.raises(NotMapped, match=match):
        MAPPERS["Loft"](context(make_bundle, feature, **kw))


def test_rails_take_no_end_condition(make_bundle):
    feature = loft_feature([profile(0), profile(1), curve("rail.0", 2, "l0")], rails=[{"entity": "SketchLine", "is_centerline": False}],
                           sections=[section(condition=direction()), section(condition=FREE)])
    refused(make_bundle, feature, "end condition")


@pytest.mark.parametrize("kind, level", [("LoftTangentEndCondition", "g1"), ("LoftSmoothEndCondition", "g2")])
def test_tangent_and_smooth_ends_are_continuity(make_bundle, kind, level):
    feature = loft_feature(sections=[section(condition=weighted(kind)), section(condition=FREE)])
    assert mapped(context(make_bundle, feature))["continuity"] == [level, "g0"]


def direction_loft(condition):
    return loft_feature(sections=[section(condition=FREE), section(condition=condition)])


def test_a_direction_end_square_to_its_section_is_first_tried_as_g1(make_bundle):
    ctx = context(make_bundle, direction_loft(direction()))
    assert mapped(ctx)["continuity"] == ["g0", "g1"]


def test_a_direction_end_takes_the_form_that_gives_fusions_shape(make_bundle):
    ctx = context(make_bundle, direction_loft(direction(math.pi / 6, 1.5)), fusion_shape="-30",
                  shape_of=lambda p: "%g" % p["leave"][1]["angle"])
    p = mapped(ctx)
    assert p["leave"] == [None, {"angle": pytest.approx(-30.0), "strength": 1.5}] and "continuity" not in p


def test_a_direction_end_that_no_form_gives_is_not_mapped(make_bundle):
    refused(make_bundle, direction_loft(direction(0.3)), "end condition", fusion_shape="x")


def test_a_direction_weight_beyond_solidcrafts_range_is_not_mapped(make_bundle):
    refused(make_bundle, direction_loft(direction(0.3, 4.0)), "weight")


def test_an_end_condition_that_the_add_in_does_not_know_is_not_mapped(make_bundle):
    refused(make_bundle, direction_loft({"type": "LoftNewEndCondition"}), "LoftNewEndCondition")
