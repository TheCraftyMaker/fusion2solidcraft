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
    (fillet_feature([{"type": "VariableRadiusFilletEdgeSet", "radius": None}]), "variable"),
    (fillet_feature([{"type": "ChordLengthFilletEdgeSet", "radius": expr("1 mm", 0.1)}]), "chord"),
    (fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": None}]), "radius"),
    (fillet_feature(fillet_feature_type="FullRound"), "full round"),
    (fillet_feature(is_g2=True), "G2"),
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
