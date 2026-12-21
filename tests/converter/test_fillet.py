import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import steps_of
from scshapes import Box, box_topology
from face_ops_support import CORNERS, USER, context, distance_param, edge, expr, fillet_feature


def test_fillet_one_constant_radius_set(make_bundle):
    ctx = context(make_bundle, fillet_feature(), [distance_param("Radius", "fillet_r")] + USER)
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p == {"name": "Fillet1", "body": "Body1", "edges": [[0.0, 10.0, 5.0], [20.0, 10.0, 5.0], [20.0, 0.0, 5.0],
                                                                [0.0, 0.0, 5.0]],
                 "radius": "fillet_r", "type": "constant", "tangent_chain": True}


def test_fillet_radius_expression(make_bundle):
    """The radius is the expression of the feature's Radius parameter, with the user parameters it names."""
    ctx = context(make_bundle, fillet_feature([{"type": "ConstantRadiusFilletEdgeSet",
                                                "radius": expr("wall * 2", 0.4)}]),
                  [distance_param("Radius", "wall * 2")] + USER)
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["radius"] == "wall * 2"


def test_fillet_radius_without_a_parameter_is_the_recorded_value(make_bundle):
    ctx = context(make_bundle, fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1.5 mm", 0.15)}]))
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["radius"] == "1.5 mm"


def test_fillet_edge_sets_become_one_blended_step(make_bundle):
    """Fusion blends all sets of a fillet together: one step lists every edge and gives each edge its own radius."""
    sets = [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)},
            {"type": "ConstantRadiusFilletEdgeSet", "radius": expr("wall * 2", 0.4)}]
    picks = [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.0"), edge(CORNERS[2], role="edges.1")]
    ctx = context(make_bundle, fillet_feature(sets, picks), [distance_param("Radius", "1 mm")] + USER)
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p == {"name": "Fillet1", "body": "Body1", "edges": [[0.0, 10.0, 5.0], [20.0, 10.0, 5.0], [20.0, 0.0, 5.0]],
                 "radius": "1 mm", "edge_radii": ["1 mm", "1 mm", "wall * 2"], "type": "constant", "tangent_chain": False}


def test_fillet_sets_are_ordered_by_set_number_not_by_pick_order(make_bundle):
    sets = [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)},
            {"type": "ConstantRadiusFilletEdgeSet", "radius": expr("2 mm", 0.2)}]
    picks = [edge(CORNERS[2], role="edges.1"), edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.0")]
    (p,) = steps_of(context(make_bundle, fillet_feature(sets, picks)), "Fillet", ["solid.fillet"])
    assert p["edges"] == [[0.0, 10.0, 5.0], [20.0, 10.0, 5.0], [20.0, 0.0, 5.0]]
    assert p["edge_radii"] == ["1 mm", "1 mm", "2 mm"]


def test_fillet_with_a_tangent_chain_and_two_sets_sends_the_picked_edges_alone(make_bundle):
    sets = [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)}] * 2
    picks = [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1")]
    (p,) = steps_of(context(make_bundle, fillet_feature(sets, picks, is_tangent_chain=True)), "Fillet", ["solid.fillet"])
    assert p["tangent_chain"] is False and len(p["edge_radii"]) == len(p["edges"]) == 2


def test_fillet_one_set_has_no_edge_radii(make_bundle):
    (p,) = steps_of(context(make_bundle, fillet_feature()), "Fillet", ["solid.fillet"])
    assert "edge_radii" not in p


def test_fillet_without_tangent_chain(make_bundle):
    ctx = context(make_bundle, fillet_feature(is_tangent_chain=False))
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["tangent_chain"] is False


@pytest.mark.parametrize("record, reason", [
    (fillet_feature([{"type": "SomeNewFilletEdgeSet", "radius": None}]), "SomeNewFilletEdgeSet"),
    (fillet_feature(fillet_feature_type="RuleFillet"), "rule fillet"),
    (fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": None}]), "radius"),
    (fillet_feature(fillet_feature_type="FullRound"), "full round"),
    (fillet_feature(is_g2=None), "G2"),
    (fillet_feature(is_rolling_ball_corner=False), "setback"),
    (fillet_feature(sets=[]), "edge set"),
    (fillet_feature(picks=[]), "edge"),
    (fillet_feature(unreadable_picks=["BRepEdge"]), "read"),
    (fillet_feature(sets=[{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)}] * 2), "edge set"),
])
def test_fillet_options_without_a_mapping_are_not_mapped(make_bundle, record, reason):
    with pytest.raises(NotMapped, match="(?i)" + reason):
        MAPPERS["Fillet"](context(make_bundle, record))


def test_fillet_edges_on_two_bodies_are_not_mapped(make_bundle):
    picks = [edge(CORNERS[0]), dict(edge(CORNERS[1]), body_token="t2")]
    ctx = context(make_bundle, fillet_feature(picks=picks))
    ctx.bodies.bind("t2", "Body2")
    ctx.session.topo["Body2"] = box_topology("Body2", Box(0, 0, 0, 20, 10, 10))
    with pytest.raises(NotMapped, match="more than one body"):
        MAPPERS["Fillet"](ctx)


CHORD = {"type": "ChordLengthFilletEdgeSet", "radius": None, "chord_length": expr("chord_w", 0.3)}
VARIABLE = {"type": "VariableRadiusFilletEdgeSet", "radius": None, "start_radius": expr("1 mm", 0.1),
            "end_radius": expr("3 mm", 0.3), "mid_points": [{"position": expr("0.25", 0.25), "radius": expr("2 mm", 0.2)}],
            "start_point_cm": [0.0, 0.0, 1.0]}
ASYMMETRIC = {"type": "AsymmetricFilletEdgeSet", "radius": None, "offset_one": expr("1 mm", 0.1),
              "offset_two": expr("3 mm", 0.3), "is_flipped": True}
ONE_EDGE = [edge(CORNERS[0])]


def _one(make_bundle, record_set, params=(), **props):
    record = fillet_feature([record_set], ONE_EDGE, **props)
    return steps_of(context(make_bundle, record, list(params) + USER), "Fillet", ["solid.fillet"])[0]


def test_legacy_bundle_type_rule_is_a_plain_fillet(make_bundle):
    ctx = context(make_bundle, fillet_feature(fillet_feature_type="Rule"))
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["type"] == "constant"


def test_chord_length_fillet_uses_the_chord_as_radius(make_bundle):
    p = _one(make_bundle, CHORD, [distance_param("ChordLen", "chord_w")])
    assert p == {"name": "Fillet1", "body": "Body1", "edges": [[0.0, 10.0, 5.0]], "radius": "chord_w", "type": "chord",
                 "tangent_chain": True}


def test_variable_fillet_gives_both_radii_and_the_start(make_bundle):
    p = _one(make_bundle, dict(VARIABLE, mid_points=[]))
    assert p == {"name": "Fillet1", "body": "Body1", "edges": [[0.0, 10.0, 5.0]], "radius": "1 mm", "radius2": "3 mm",
                 "type": "variable", "start": [0.0, 0.0, 10.0], "tangent_chain": True}


def test_variable_fillet_with_equal_radii_needs_no_start(make_bundle):
    equal = dict(VARIABLE, end_radius=expr("1 mm", 0.1), start_point_cm=None, mid_points=[])
    assert _one(make_bundle, equal)["radius2"] == "1 mm"


def test_asymmetric_fillet_becomes_two_distances(make_bundle):
    p = _one(make_bundle, ASYMMETRIC, [distance_param("EdgeOffset1", "1 mm")])
    assert p == {"name": "Fillet1", "body": "Body1", "edges": [[0.0, 10.0, 5.0]], "type": "two_distance",
                 "distance": "1 mm", "distance2": "3 mm", "flip": True, "tangent_chain": True}


def test_asymmetric_fillet_keeps_the_curvature_continuity_that_fusion_gives_it(make_bundle):
    p = _one(make_bundle, dict(ASYMMETRIC, continuity="Curvature"), is_g2=True)
    assert p["type"] == "two_distance"


def test_tangent_continuity_stays_constant(make_bundle):
    tangent = {"type": "ConstantRadiusFilletEdgeSet", "radius": expr("2 mm", 0.2), "continuity": "Tangent"}
    assert _one(make_bundle, tangent)["type"] == "constant"


def test_setback_corner_flag_does_not_matter_for_one_edge(make_bundle):
    assert _one(make_bundle, CHORD, [distance_param("ChordLen", "chord_w")], is_rolling_ball_corner=False)["type"] == "chord"


@pytest.mark.parametrize("record, reason", [
    (fillet_feature([dict(CHORD, chord_length=None)], ONE_EDGE), "chord"),
    (fillet_feature([dict(VARIABLE, start_radius=None)], ONE_EDGE), "radius"),
    (fillet_feature([dict(VARIABLE, start_point_cm=None, mid_points=[])], ONE_EDGE), "start"),
    (fillet_feature([VARIABLE], ONE_EDGE), "mid radii"),
    (fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("2 mm", 0.2), "continuity": "Curvature"}],
                    ONE_EDGE), "G2"),
    (fillet_feature([dict(ASYMMETRIC, offset_two=None)], ONE_EDGE), "distance"),
    (fillet_feature([dict(ASYMMETRIC, is_flipped=None)], ONE_EDGE), "flip"),
    (fillet_feature([CHORD, CHORD], [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1")]), "more than one"),
    (fillet_feature([CHORD, {"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)}],
                    [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1")]), "more than one"),
    (fillet_feature([dict(CHORD, continuity="Curvature")], ONE_EDGE), "G2"),
    (fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1), "continuity": "Connected"}],
                    ONE_EDGE), "continuity"),
    (fillet_feature([CHORD], [edge(CORNERS[0]), edge(CORNERS[1])], is_rolling_ball_corner=False), "setback"),
])
def test_fillet_option_combinations_without_a_mapping_are_not_mapped(make_bundle, record, reason):
    with pytest.raises(NotMapped, match="(?i)" + reason):
        MAPPERS["Fillet"](context(make_bundle, record))


def test_sets_of_different_continuity_are_not_blended_into_one_step(make_bundle):
    sets = [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1), "continuity": "Tangent"},
            {"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1), "continuity": "Connected"}]
    picks = [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1")]
    with pytest.raises(NotMapped, match="(?i)continuity"):
        MAPPERS["Fillet"](context(make_bundle, fillet_feature(sets, picks)))
