import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.bundle import _load_schema, validate
from mapper_support import steps_of
from scshapes import Box, box_topology
from face_ops_support import CORNERS, USER, context, edge
from chamfer_support import ANGLE, TWO, angled, chamfer_feature, edge_set, two

TWO_EDGES = [[0.0, 10.0, 5.0], [20.0, 10.0, 5.0]]


def test_equal_distance_chamfer(make_bundle):
    (p,) = steps_of(context(make_bundle, chamfer_feature()), "Chamfer", ["solid.chamfer"])
    assert p == {"name": "Chamfer1", "body": "Body1", "edges": TWO_EDGES, "distance": "1 mm", "tangent_chain": False}


def test_equal_distance_follows_the_user_parameter(make_bundle):
    """The distance is the expression the user wrote, with the names that SolidCraft knows."""
    (p,) = steps_of(context(make_bundle, chamfer_feature([edge_set(distance=("wall", 0.2))]), USER), "Chamfer",
                    ["solid.chamfer"])
    assert p["distance"] == "wall"


def test_equal_distance_chamfer_keeps_the_tangent_chain(make_bundle):
    (p,) = steps_of(context(make_bundle, chamfer_feature([edge_set(is_tangent_chain=True)])), "Chamfer", ["solid.chamfer"])
    assert p["tangent_chain"] is True


def test_two_distances_chamfer(make_bundle):
    (p,) = steps_of(context(make_bundle, chamfer_feature([two()])), "Chamfer", ["solid.chamfer"])
    assert p["distance"] == "1 mm" and p["distance2"] == "3 mm" and "flip" not in p and "angle" not in p


def test_two_distances_flipped_chamfer_sets_flip(make_bundle):
    (p,) = steps_of(context(make_bundle, chamfer_feature([two(flipped=True)])), "Chamfer", ["solid.chamfer"])
    assert p["flip"] is True


def test_distance_and_angle_chamfer(make_bundle):
    (p,) = steps_of(context(make_bundle, chamfer_feature([angled()])), "Chamfer", ["solid.chamfer"])
    assert p["distance"] == "2 mm" and p["angle"] == "30 deg" and "distance2" not in p and "flip" not in p


def test_distance_and_angle_without_an_expression_gives_degrees(make_bundle):
    record = chamfer_feature([edge_set(ANGLE, distance=("2 mm", 0.2), angle=("", 0.5235987755982988), is_flipped=False)])
    (p,) = steps_of(context(make_bundle, record), "Chamfer", ["solid.chamfer"])
    assert p["angle"] == "30 deg"


def test_distance_and_angle_flipped_chamfer_sets_flip(make_bundle):
    (p,) = steps_of(context(make_bundle, chamfer_feature([angled(flipped=True)])), "Chamfer", ["solid.chamfer"])
    assert p["flip"] is True


def test_each_edge_set_becomes_one_step_with_its_own_edges_and_values(make_bundle):
    record = chamfer_feature([edge_set(), two(flipped=True)],
                             [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1"),
                              edge(CORNERS[2], role="edges.1")])
    first, second = steps_of(context(make_bundle, record), "Chamfer", ["solid.chamfer", "solid.chamfer"])
    assert first["name"] != second["name"]
    assert first["edges"] == [[0.0, 10.0, 5.0]] and first["distance"] == "1 mm" and "distance2" not in first
    assert second["edges"] == [[20.0, 10.0, 5.0], [20.0, 0.0, 5.0]] and second["distance2"] == "3 mm"
    assert second["flip"] is True and second["body"] == "Body1"


def test_edge_sets_are_ordered_by_set_number_not_by_pick_order(make_bundle):
    record = chamfer_feature([edge_set(), two()], [edge(CORNERS[1], role="edges.1"), edge(CORNERS[0], role="edges.0")])
    first, second = steps_of(context(make_bundle, record), "Chamfer", ["solid.chamfer", "solid.chamfer"])
    assert first["edges"] == [[0.0, 10.0, 5.0]] and second["edges"] == [[20.0, 10.0, 5.0]]


@pytest.mark.parametrize("record, reason", [
    (chamfer_feature(corner="Miter"), "miter"),
    (chamfer_feature(corner="Blend"), "blend"),
    (chamfer_feature(corner=None), "corner"),
    (chamfer_feature(corner=7), "corner"),
    (chamfer_feature(sets=[]), "edge set"),
    (chamfer_feature(picks=[]), "edge"),
    (chamfer_feature([edge_set("OtherChamferEdgeSet")]), "OtherChamferEdgeSet"),
    (chamfer_feature([edge_set(distance=None)]), "distance"),
    (chamfer_feature([edge_set(TWO, is_flipped=False)]), "second distance"),
    (chamfer_feature([edge_set(ANGLE, is_flipped=False)]), "angle"),
    (chamfer_feature([edge_set(is_tangent_chain=None)]), "tangent chain"),
    (chamfer_feature([two(flipped=None)]), "flip"),
    (chamfer_feature(unreadable_picks=["BRepEdge"]), "read"),
    (chamfer_feature(picks=[edge(CORNERS[0], role="edges.1")]), "edge sets"),
])
def test_chamfer_options_without_a_mapping_are_not_mapped(make_bundle, record, reason):
    with pytest.raises(NotMapped, match="(?i)" + reason):
        MAPPERS["Chamfer"](context(make_bundle, record))


def test_chamfer_edges_on_two_bodies_are_not_mapped(make_bundle):
    picks = [edge(CORNERS[0], role="edges.0"), dict(edge(CORNERS[1], role="edges.0"), body_token="t2")]
    ctx = context(make_bundle, chamfer_feature(picks=picks))
    ctx.bodies.bind("t2", "Body2")
    ctx.session.topo["Body2"] = box_topology("Body2", Box(0, 0, 0, 20, 10, 10))
    with pytest.raises(NotMapped, match="more than one body"):
        MAPPERS["Chamfer"](ctx)


def test_a_chamfer_record_of_an_older_add_in_is_valid_and_falls_back(make_bundle):
    """The add-in wrote a Chamfer with no properties before it had a reader. Such a bundle must still load."""
    record = chamfer_feature()
    record["properties"] = {}
    record["picks"] = []
    assert validate(record, _load_schema("feature")) == []
    with pytest.raises(NotMapped, match="corner type"):
        MAPPERS["Chamfer"](context(make_bundle, record))
