import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import steps_of
from scshapes import Box, box_topology
from face_ops_support import TOP, context, distance_param, expr, offset_feature


def test_offset_faces_maps_to_solid_offset_face(make_bundle):
    ctx = context(make_bundle, offset_feature(), [distance_param("distance", "press")])
    (p,) = steps_of(ctx, "OffsetFaces", ["solid.offset_face"])
    assert p == {"name": "OffsetFaces1", "body": "Body1", "faces": [[10.0, 5.0, 10.0]], "distance": "press"}


def test_offset_faces_without_a_model_parameter_gives_the_recorded_distance(make_bundle):
    ctx = context(make_bundle, offset_feature(expr("-1.5 mm", -0.15)))
    (p,) = steps_of(ctx, "OffsetFaces", ["solid.offset_face"])
    assert p["distance"] == "-1.5 mm"


def test_offset_faces_without_a_distance_is_not_mapped(make_bundle):
    with pytest.raises(NotMapped, match="distance"):
        MAPPERS["OffsetFaces"](context(make_bundle, offset_feature(None)))


def test_offset_faces_without_faces_is_not_mapped(make_bundle):
    with pytest.raises(NotMapped, match="face"):
        MAPPERS["OffsetFaces"](context(make_bundle, offset_feature(picks=())))


def test_offset_faces_on_two_bodies_is_not_mapped(make_bundle):
    other = dict(TOP, body_token="t2")
    ctx = context(make_bundle, offset_feature(picks=(TOP, other)))
    ctx.bodies.bind("t2", "Body2")
    ctx.session.topo["Body2"] = box_topology("Body2", Box(0, 0, 0, 20, 10, 10))
    with pytest.raises(NotMapped, match="more than one body"):
        MAPPERS["OffsetFaces"](ctx)
