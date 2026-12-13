"""Fusion NURBS face picks against the analytic face SolidCraft has at the point (police items 102, 103 and 105)."""

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.picks import Unresolved, resolve_face
from scfakes import FakeSession
from test_resolve_picks import ctx_with, face


def torus_context(extra_faces=()):
    torus = {"index": 0, "name": "T", "area": 6.34, "centroid": [0, 0, 0], "point": [0, 0, 0], "surface_type": "torus",
             "torus": {"center": [0, 0, 0], "axis": [0, 0, 1], "major": 10.0, "minor": 2.0}}
    session = FakeSession({"Body": {}}, {"Body": {"body": "Body", "faces": [torus, *extra_faces], "edges": []}})
    bodies = BodyMap()
    bodies.bind("t1", "Body")
    return ctx_with(session, bodies)


NURBS_POINT = [10.0, 0.0, 2.0]


def test_nurbs_pick_matches_the_only_face_at_the_point_within_one_percent():
    assert resolve_face(torus_context(), face(NURBS_POINT, "NurbsSurfaceType", 6.36)) == pytest.approx(NURBS_POINT)


def test_nurbs_pick_with_a_larger_area_gap_is_unresolved():
    with pytest.raises(Unresolved):
        resolve_face(torus_context(), face(NURBS_POINT, "NurbsSurfaceType", 7.0))


def test_nurbs_pick_is_unresolved_when_a_face_of_the_body_has_no_surface_data():
    hidden = {"index": 1, "name": "S", "area": 3.0, "centroid": [50, 0, 0], "point": [50, 0, 0], "surface_type": "bspline"}
    with pytest.raises(Unresolved):
        resolve_face(torus_context([hidden]), face(NURBS_POINT, "NurbsSurfaceType", 6.36))


def test_plane_pick_never_takes_the_one_percent_area_gap():
    plane = {"index": 0, "name": "P", "area": 100.0, "centroid": [5, 5, 0], "point": [5, 5, 0], "plane_normal": [0, 0, 1],
             "surface_type": "plane"}
    session = FakeSession({"Body": {}}, {"Body": {"body": "Body", "faces": [plane], "edges": []}})
    bodies = BodyMap()
    bodies.bind("t1", "Body")
    with pytest.raises(Unresolved):
        resolve_face(ctx_with(session, bodies), face([5, 5, 0], area_mm2=100.5))


def test_nurbs_pick_with_two_faces_at_the_point_is_unresolved():
    twin = {"index": 1, "name": "T2", "area": 6.34, "centroid": [0, 0, 0], "point": [0, 0, 0], "surface_type": "torus",
            "torus": {"center": [0, 0, 0], "axis": [0, 0, 1], "major": 10.0, "minor": 2.0}}
    with pytest.raises(Unresolved):
        resolve_face(torus_context([twin]), face(NURBS_POINT, "NurbsSurfaceType", 6.36))
