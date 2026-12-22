"""The Loft mapper: sections, rails, centerline, and the shape check that decides them."""
import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from face_ops_support import BODY_TOKEN
from loft_support import (FREE, RESULT, context, curve, face, loft_feature, mapped, participant, point, profile,
                          section, weighted)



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


def top_edge(n, x_cm, y_cm, length_cm):
    return {"kind": "edge", "role": "section.%d" % n, "body_token": BODY_TOKEN, "point_cm": [x_cm, y_cm, 1.0],
            "curve": "Line3D", "length_cm": length_cm}


TOP_EDGES = [top_edge(0, 1.0, 0.0, 2.0), top_edge(0, 1.0, 1.0, 2.0), top_edge(0, 0.0, 0.5, 1.0), top_edge(0, 2.0, 0.5, 1.0)]


def with_named_edges(ctx):
    """Names each edge of the fake box after the two faces that it bounds, as body_topology does."""
    topo = ctx.session.topo["Body1"]
    for edge in topo["edges"]:
        edge["name"] = "|".join(f["name"] for f in topo["faces"] if all(
            abs(sum((p - q) * n for p, q, n in zip(end, f["point"], f["plane_normal"]))) < 1e-9
            for end in (edge["start"], edge["end"])))
    return ctx


def test_the_edges_around_a_planar_face_are_that_face_section(make_bundle):
    feature = loft_feature(TOP_EDGES + [profile(1)], [section("BRepEdge", weighted("LoftTangentEndCondition")),
                                                      section(condition=FREE)])
    params = mapped(with_named_edges(context(make_bundle, feature)))
    assert params["sections"][0] == {"face": [10.0, 5.0, 10.0], "body": "Body1"}
    assert params["continuity"] == ["g1", "g0"]


def test_edges_that_are_not_the_whole_boundary_of_a_planar_face_are_not_mapped(make_bundle):
    feature = loft_feature(TOP_EDGES[:2] + [profile(1)], [section("BRepEdge", FREE), section(condition=FREE)])
    with pytest.raises(NotMapped, match="boundary of one planar face"):
        MAPPERS["Loft"](with_named_edges(context(make_bundle, feature)))


def test_another_kind_of_section_is_not_mapped(make_bundle):
    axis = {"kind": "axis", "role": "section.0", "name": "X"}
    refused(make_bundle, loft_feature([axis, profile(1)]), "sketch profile, a planar face or a sketch point")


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
