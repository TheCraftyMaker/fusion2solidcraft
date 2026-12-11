import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import steps_of
from face_ops_support import (
    HOLE_WALL,
    context,
    feature,
    hole_topology,
)


def test_delete_face_heal(make_bundle):
    """Fusion's Delete Face closes the gap with the faces around it (the fixture's through hole disappears and the
    body is whole again), so the step heals and does not grow the pick."""
    ctx = context(make_bundle, feature("DeleteFace", {}, [HOLE_WALL]), topology=hole_topology())
    (p,) = steps_of(ctx, "DeleteFace", ["face.delete"])
    assert p == {"name": "DeleteFace1", "body": "Body1", "faces": [[10.0, 8.0, 5.0]], "heal": True, "grow": False}


def test_delete_face_with_unreadable_picks_is_not_mapped(make_bundle):
    record = feature("DeleteFace", {"unreadable_picks": ["BRepFace"]}, [HOLE_WALL])
    with pytest.raises(NotMapped, match="read"):
        MAPPERS["DeleteFace"](context(make_bundle, record, topology=hole_topology()))
