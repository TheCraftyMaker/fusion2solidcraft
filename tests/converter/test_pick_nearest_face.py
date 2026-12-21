"""A face pick whose point lies on the Fusion face, with a nearly tangent plane a few micrometres away (Chassis items 14,
15, 19 and 20: a cone with two chamfer planes 0.0014 mm beside it)."""

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.picks import Unresolved, resolve_face
from scfakes import FakeSession
from test_resolve_picks import ctx_with, face

CONE_AREA = 46.97
POINT = [0.0, 0.0, 5.0]


def cone_face():
    return {"index": 0, "name": "C", "area": CONE_AREA, "centroid": [0, 0, 5], "point": [0, 0, 5], "surface_type": "cone",
            "cone": {"apex": [0, 0, 0], "axis": [0, 0, 1], "half_angle_deg": 45.0}}


def plane_face(offset_mm, area=0.52, index=1):
    return {"index": index, "name": f"P{index}", "area": area, "centroid": [0, 0, 5], "point": [offset_mm, 0.0, 5.0],
            "plane_normal": [1.0, 0.0, 0.0], "surface_type": "plane"}


def context(*extra, edges=()):
    faces = [cone_face(), *extra]
    session = FakeSession({"Body": {}}, {"Body": {"body": "Body", "faces": faces, "edges": list(edges)}})
    bodies = BodyMap()
    bodies.bind("t1", "Body")
    return ctx_with(session, bodies)


def cone_pick(point=POINT):
    return face(point, "ConeSurfaceType", CONE_AREA)


def moved(point, dx):
    return [point[0] + dx, point[1], point[2]]


def test_cone_pick_resolves_when_a_plane_lies_micrometres_away():
    on_cone = [5.0, 0.0, 5.0]
    ctx = context(plane_face(on_cone[0] - 0.0014))
    assert resolve_face(ctx, cone_pick(on_cone)) == pytest.approx(on_cone)


def test_cone_pick_is_unresolved_when_the_plane_is_as_close_as_the_cone():
    on_cone = [5.0, 0.0, 5.0]
    ctx = context(plane_face(on_cone[0]))
    with pytest.raises(Unresolved):
        resolve_face(ctx, cone_pick(on_cone))


def test_cone_pick_is_unresolved_when_the_point_is_off_the_cone_by_a_micrometre():
    off_cone = [5.0, 0.0, 5.0 + 1.5e-3]
    ctx = context(plane_face(off_cone[0] - 0.0014))
    with pytest.raises(Unresolved):
        resolve_face(ctx, cone_pick(off_cone))


def unnamed_normal_plane(x, index=3):
    """A planar face that body_topology gives with no plane_normal, and its boundary: a square in the plane X = x."""
    name = f"N{index}"
    corners = [[x, 0, 0], [x, 10, 0], [x, 10, 10], [x, 0, 10]]
    edges = [{"name": f"{name}|n{i}", "start": a, "end": corners[(i + 1) % 4], "mid": [(u + v) / 2 for u, v in
             zip(a, corners[(i + 1) % 4])], "length": 10.0, "index": i} for i, a in enumerate(corners)]
    face_ = {"index": index, "name": name, "area": 100.0, "centroid": [x, 5, 5], "point": [x, 5, 5], "plane_normal": None,
             "surface_type": "plane"}
    return face_, edges


def test_far_plane_without_a_normal_does_not_block_the_nearest_face():
    on_cone = [5.0, 0.0, 5.0]
    far, edges = unnamed_normal_plane(-50.0)
    ctx = context(plane_face(on_cone[0] - 0.0014), far, edges=edges)
    assert resolve_face(ctx, cone_pick(on_cone)) == pytest.approx(on_cone)


def test_near_plane_without_a_normal_blocks_the_nearest_face():
    on_cone = [5.0, 0.0, 5.0]
    near, edges = unnamed_normal_plane(on_cone[0] - 5e-5)
    ctx = context(plane_face(on_cone[0] - 0.0014), near, edges=edges)
    with pytest.raises(Unresolved):
        resolve_face(ctx, cone_pick(on_cone))


def test_nearest_face_rule_needs_every_face_to_have_a_surface_description():
    on_cone = [5.0, 0.0, 5.0]
    hidden = {"index": 2, "name": "S", "area": 3.0, "centroid": on_cone, "point": on_cone, "surface_type": "bspline"}
    ctx = context(plane_face(on_cone[0] - 0.0014), hidden)
    with pytest.raises(Unresolved):
        resolve_face(ctx, cone_pick(on_cone))
