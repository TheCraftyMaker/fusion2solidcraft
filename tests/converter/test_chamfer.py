import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.bundle import _load_schema, validate
from mapper_support import steps_of
from scshapes import Box, box_topology
from face_ops_support import CORNERS, USER, context, edge
from chamfer_support import ANGLE, TWO, angled, chamfer_feature, edge_set, probe_context, two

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


def mapped(make_bundle, record, fusion_shape):
    ctx = probe_context(make_bundle, record, fusion_shape)
    return ctx, [s["params"] for s in MAPPERS["Chamfer"](ctx)]


def test_two_distances_chamfer(make_bundle):
    _, (p,) = mapped(make_bundle, chamfer_feature([two()]), "P")
    assert p["distance"] == "1 mm" and p["distance2"] == "3 mm" and "flip" not in p and "angle" not in p


def test_two_distances_flipped_chamfer_sets_flip(make_bundle):
    _, (p,) = mapped(make_bundle, chamfer_feature([two(flipped=True)]), "F")
    assert p["flip"] is True


def test_distance_and_angle_chamfer(make_bundle):
    _, (p,) = mapped(make_bundle, chamfer_feature([angled()]), "P")
    assert p["distance"] == "2 mm" and p["angle"] == "30 deg" and "distance2" not in p and "flip" not in p


def test_distance_and_angle_without_an_expression_gives_degrees(make_bundle):
    record = chamfer_feature([edge_set(ANGLE, distance=("2 mm", 0.2), angle=("", 0.5235987755982988), is_flipped=False)])
    _, (p,) = mapped(make_bundle, record, "P")
    assert p["angle"] == "30.0 deg"


def test_an_angle_of_numbers_only_has_the_unit_that_fusion_read(make_bundle):
    """0.5 in a design with radians is 28.6 degrees. SolidCraft reads a bare 0.5 as degrees."""
    record = chamfer_feature([edge_set(ANGLE, distance=("2 mm", 0.2), angle=("0.5", 0.5), is_flipped=False)])
    _, (p,) = mapped(make_bundle, record, "P")
    assert p["angle"] == "28.647889757 deg"


def test_distance_and_angle_flipped_chamfer_sets_flip(make_bundle):
    _, (p,) = mapped(make_bundle, chamfer_feature([angled(flipped=True)]), "F")
    assert p["flip"] is True


@pytest.mark.parametrize("recorded, fusion_shape, flip", [(False, "F", True), (True, "P", None)])
def test_the_orientation_follows_fusions_result_when_the_recorded_flag_gives_another_shape(make_bundle, recorded,
                                                                                           fusion_shape, flip):
    """SolidCraft puts the first distance on another face than Fusion on some edges."""
    _, (p,) = mapped(make_bundle, chamfer_feature([two(flipped=recorded)]), fusion_shape)
    assert p.get("flip") is flip


def test_the_orientation_probe_leaves_the_session_as_it_was(make_bundle):
    ctx, _ = mapped(make_bundle, chamfer_feature([two()]), "F")
    assert ctx.session.bodies == {"Body1": {"shape": ""}}


def test_each_asymmetric_set_gets_its_own_flip(make_bundle):
    record = chamfer_feature([two(), angled()], [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1")])
    _, (first, second) = mapped(make_bundle, record, "PF")
    assert "flip" not in first and second["flip"] is True


def test_an_equal_distance_chamfer_does_not_probe(make_bundle):
    ctx, _ = mapped(make_bundle, chamfer_feature(), "")
    assert not ctx.session.calls("checkpoint") and not ctx.session.calls("batch")


def test_no_orientation_that_gives_fusions_shape_is_not_mapped(make_bundle):
    ctx = probe_context(make_bundle, chamfer_feature([two()]), "nothing")
    with pytest.raises(NotMapped, match="shape"):
        MAPPERS["Chamfer"](ctx)
    assert ctx.session.bodies == {"Body1": {"shape": ""}}


def test_an_asymmetric_chamfer_without_fusions_result_is_not_mapped(make_bundle):
    with pytest.raises(NotMapped, match="Fusion result"):
        MAPPERS["Chamfer"](context(make_bundle, chamfer_feature([two()])))


def test_a_refused_chamfer_keeps_the_recorded_steps(make_bundle):
    """The batch of the conversion then reports what SolidCraft says."""
    ctx = probe_context(make_bundle, chamfer_feature([two()]), "P")
    ctx.session.fail["solid.chamfer"] = lambda params: True
    (step,) = MAPPERS["Chamfer"](ctx)
    assert "flip" not in step["params"]


def test_each_edge_set_becomes_one_step_with_its_own_edges_and_values(make_bundle):
    record = chamfer_feature([edge_set(), two(flipped=True)],
                             [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.1"),
                              edge(CORNERS[2], role="edges.1")])
    _, (first, second) = mapped(make_bundle, record, "PF")
    assert first["name"] != second["name"]
    assert first["edges"] == [[0.0, 10.0, 5.0]] and first["distance"] == "1 mm" and "distance2" not in first
    assert second["edges"] == [[20.0, 10.0, 5.0], [20.0, 0.0, 5.0]] and second["distance2"] == "3 mm"
    assert second["flip"] is True and second["body"] == "Body1"


def test_edge_sets_are_ordered_by_set_number_not_by_pick_order(make_bundle):
    record = chamfer_feature([edge_set(), two()], [edge(CORNERS[1], role="edges.1"), edge(CORNERS[0], role="edges.0")])
    _, (first, second) = mapped(make_bundle, record, "PP")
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


def test_a_probed_chamfer_marks_its_shape_as_proven(make_bundle):
    ctx, _ = mapped(make_bundle, chamfer_feature([two()]), "F")
    assert ctx.shape_proven


def test_an_equal_distance_chamfer_is_not_marked_as_proven(make_bundle):
    ctx, _ = mapped(make_bundle, chamfer_feature(), "")
    assert not ctx.shape_proven


def test_a_refused_chamfer_is_not_marked_as_proven(make_bundle):
    ctx = probe_context(make_bundle, chamfer_feature([two()]), "P")
    ctx.session.fail["solid.chamfer"] = lambda params: True
    MAPPERS["Chamfer"](ctx)
    assert not ctx.shape_proven


def test_an_edge_set_with_no_edges_names_the_cause(make_bundle):
    record = chamfer_feature(picks=[], unreadable_picks=["EqualDistanceChamferEdgeSet with no edges"])
    with pytest.raises(NotMapped, match="EqualDistanceChamferEdgeSet with no edges"):
        MAPPERS["Chamfer"](context(make_bundle, record))
