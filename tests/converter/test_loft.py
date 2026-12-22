"""The Loft mapper: sections, rails, centerline, end conditions, and the shape check that decides them."""
import math

import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from loft_support import (FREE, RESULT, context, curve, direction, face, loft_feature, mapped, participant, point,
                          profile, section, weighted)


def refused(make_bundle, feature, match, **kw):
    with pytest.raises(NotMapped, match=match):
        MAPPERS["Loft"](context(make_bundle, feature, **kw))


def test_two_profile_sections_keep_their_order(make_bundle):
    ctx = context(make_bundle, loft_feature([profile(1, sketch=1), profile(0, sketch=0)]))
    p = mapped(ctx)
    assert p["sections"] == [{"sketch": "Sketch1", "profiles": [0]}, {"sketch": "Sketch2", "profiles": [0]}]
    assert p["name"] == "Loft1" and p["operation"] == "new" and p["body_name"] == "Body2" and p["exact_regions"] is True
    assert "continuity" not in p and "leave" not in p and "rails" not in p
    assert ctx.shape_proven and ctx.session.bodies == {"Body1": {"shape": "before"}}


def test_a_loft_whose_shape_differs_from_fusions_is_not_mapped(make_bundle):
    """A twisted loft has the counts of the straight one, so only the surfaces show it."""
    ctx = context(make_bundle, loft_feature(), fusion_shape="straight", shape_of=lambda params: "twisted")
    with pytest.raises(NotMapped, match="does not give the shape of Fusion's result"):
        MAPPERS["Loft"](ctx)
    assert ctx.session.bodies == {"Body1": {"shape": "before"}}


def test_a_refused_loft_keeps_its_step_so_the_conversion_reports_why(make_bundle):
    ctx = context(make_bundle, loft_feature())
    ctx.session.fail["solid.loft"] = lambda params: True
    assert mapped(ctx)["sections"] and not ctx.shape_proven


def test_a_loft_without_a_fusion_result_is_not_mapped(make_bundle):
    refused(make_bundle, loft_feature(operation="Join"), "no Fusion result", result=None)


def test_a_suppressed_loft_is_not_probed(make_bundle):
    ctx = context(make_bundle, loft_feature(operation="Join"), suppressed=True)
    assert mapped(ctx)["sections"] and not ctx.session.calls("batch")


def test_a_planar_face_section(make_bundle):
    feature = loft_feature([face(0), profile(1)], [section("BRepFace", FREE), section(condition=FREE)])
    assert mapped(context(make_bundle, feature))["sections"][0] == {"face": [10.0, 5.0, 10.0], "body": "Body1"}


def test_a_curved_face_section_is_not_mapped(make_bundle):
    curved = dict(face(0), surface="Cylinder")
    refused(make_bundle, loft_feature([curved, profile(1)]), "planar")


@pytest.mark.parametrize("condition, tip", [("LoftPointSharpEndCondition", "pointed"),
                                            ("LoftPointTangentEndCondition", "tangent")])
def test_a_point_section_names_the_sketch_point_at_the_recorded_place(make_bundle, condition, tip):
    feature = loft_feature([profile(0), point(1, sketch=2)],
                           [section(condition=FREE), section("SketchPoint", weighted(condition))])
    ctx = context(make_bundle, feature)
    ctx.session.inspected["Sketch3"] = {"points": [{"id": "origin", "world": [0, 0, 20]},
                                                   {"id": "p4", "world": [10, 5, 20]}]}
    assert mapped(ctx)["sections"][1] == {"sketch": "Sketch3", "point": "p4", "tip": tip}


def test_a_point_that_solidcraft_does_not_have_is_not_mapped(make_bundle):
    feature = loft_feature([profile(0), point(1, sketch=2)], [section(condition=FREE), section("SketchPoint", FREE)])
    refused(make_bundle, feature, "no point")


def test_a_weighted_tangent_point_is_not_mapped(make_bundle):
    feature = loft_feature([profile(0), point(1, sketch=2)], [
        section(condition=FREE), section("SketchPoint", weighted("LoftPointTangentEndCondition", 2.0))])
    ctx = context(make_bundle, feature)
    ctx.session.inspected["Sketch3"] = {"points": [{"id": "p4", "world": [10, 5, 20]}]}
    with pytest.raises(NotMapped, match="weight"):
        MAPPERS["Loft"](ctx)


def test_another_kind_of_section_is_not_mapped(make_bundle):
    edge = {"kind": "edge", "role": "section.0", "body_token": "x", "point_cm": [0, 0, 0]}
    refused(make_bundle, loft_feature([edge, profile(1)]), "sketch profile, a planar face or a sketch point")


def test_a_section_without_a_pick_is_not_mapped(make_bundle):
    refused(make_bundle, loft_feature([profile(0)]), "section 2")


def test_rails_are_sketch_curve_chains(make_bundle):
    feature = loft_feature([profile(0), profile(1), curve("rail.0", 2, "l0"), curve("rail.0", 2, "l1")],
                           rails=[{"entity": "Path", "is_centerline": False}])
    p = mapped(context(make_bundle, feature))
    assert p["rails"] == [{"sketch": "Sketch3", "curves": ["c10", "c11"]}] and "centerline" not in p


def test_a_centerline(make_bundle):
    feature = loft_feature([profile(0), profile(1), curve("rail.0", 2, "l0")],
                           rails=[{"entity": "SketchLine", "is_centerline": True}])
    p = mapped(context(make_bundle, feature))
    assert p["centerline"] == {"sketch": "Sketch3", "curves": ["c10"]} and "rails" not in p


def test_a_rail_along_a_body_edge_is_not_mapped(make_bundle):
    edge = {"kind": "edge", "role": "rail.0", "body_token": "x", "point_cm": [0, 0, 0]}
    refused(make_bundle, loft_feature([profile(0), profile(1), edge], rails=[{"entity": "BRepEdge", "is_centerline": False}]),
            "sketch curves")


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


def test_a_closed_loft_ends_on_its_first_section(make_bundle):
    feature = loft_feature([profile(0), profile(1), profile(2)], [section(), section(), section()], is_closed=True)
    p = mapped(context(make_bundle, feature))
    assert [s["sketch"] for s in p["sections"]] == ["Sketch1", "Sketch2", "Sketch3", "Sketch1"]


def test_a_closed_loft_with_another_shape_names_the_cause(make_bundle):
    feature = loft_feature([profile(0), profile(1), profile(2)], [section(), section(), section()], is_closed=True)
    refused(make_bundle, feature, "closed", fusion_shape="x")


def test_a_cut_names_its_participants(make_bundle):
    feature = loft_feature([profile(0), profile(1), participant()], operation="Cut")
    p = mapped(context(make_bundle, feature, result=[dict(RESULT[0], token="tok")]))
    assert p["operation"] == "cut" and p["targets"] == ["Body1"] and "body_name" not in p


def test_a_join_without_participants_touches_every_body(make_bundle):
    p = mapped(context(make_bundle, loft_feature(operation="Join")))
    assert p["operation"] == "join" and p["all_bodies_touched"] is True


@pytest.mark.parametrize("props, match", [
    ({"is_solid": False}, "surface"),
    ({"operation": "NewComponent"}, "NewComponent"),
    ({"operation": 9}, "unknown operation"),
    ({"read_errors": ["loftSections: RuntimeError"]}, "could not read"),
    ({"unreadable_picks": ["Mystery"]}, "does not record"),
])
def test_records_that_cannot_be_mapped(make_bundle, props, match):
    feature = loft_feature()
    feature["properties"].update(props)
    refused(make_bundle, feature, match)


def test_a_record_of_an_old_add_in_is_not_mapped(make_bundle):
    feature = loft_feature()
    feature["properties"] = {}
    refused(make_bundle, feature, "did not give")


def test_a_section_over_two_sketches_is_not_mapped(make_bundle):
    refused(make_bundle, loft_feature([profile(0), profile(0, sketch=1), profile(1)]), "more than one sketch")
