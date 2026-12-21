"""Face picks: a Fusion face as a world point that SolidCraft snaps to the face with the recorded type and area.

Four cases resolve although a face at the point has another type or area: a planar face with an exact boundary that lacks
the point is not counted; a Fusion NURBS face matches the one analytic face at the point within 1 % of its area; a
point on the edge between two faces is replaced by the centroid of the one face that matches; and a point that lies on
the one matching face, with every other face thousands of times farther away, goes to that face as it is.
"""

from __future__ import annotations

from typing import List, Optional, Sequence

from .face_region import INSIDE, OUTSIDE, UNKNOWN, boundary_edges, clearance, locate
from .pick_base import Unresolved, _close, _owner, _point
from .topology import POINT_TOL_MM, face_distance, surface_kind
from .vectors import cross, dot, norm, sub, unit

NURBS_AREA_REL = 1e-2
ON_SURFACE_MM = 1e-6
NEAREST_MARGIN = 100.0


def _locate(ctx, body: str, f: dict, p: Sequence[float]) -> str:
    """Where p lies on the planar face f. A face whose edges are not all straight is judged with the kernel's own
    description of it (inspect.face_kernel_info), when this SolidCraft has the command."""
    topo = ctx.topology(body)
    where = locate(topo, f, p)
    if where == UNKNOWN and f.get("plane_normal"):
        info = ctx.face_info(body, f.get("index"))
        if info is not None:
            where = locate(topo, f, p, info)
    return where


def _faces_at(ctx, body: str, p: Sequence[float]):
    """The faces within POINT_TOL_MM of p that can still be the face SolidCraft snaps to, and the number of faces whose
    surface body_topology does not describe. A planar face with an exact boundary that lacks the point is dropped."""
    hits, undescribed = [], 0
    for f in ctx.topology(body).get("faces", []):
        d = face_distance(f, p)
        if d is None:
            undescribed += 1
        elif d <= POINT_TOL_MM and _locate(ctx, body, f, p) != OUTSIDE:
            hits.append(f)
    return hits, undescribed


def _matches(f: dict, want_kind: str, want_area: float) -> bool:
    return surface_kind(f.get("surface_type")) == want_kind and _close(f["area"], want_area)


def _only_face_at(ctx, body: str, f: dict, p: Sequence[float]) -> bool:
    hits, _ = _faces_at(ctx, body, p)
    return [h.get("name") for h in hits] == [f.get("name")]


def _clear_point_in(ctx, body: str, f: dict) -> Optional[List[float]]:
    """The centroid of a planar face, when it lies inside the face with room to spare and on no other face."""
    point = f.get("centroid")
    if not point or not f.get("plane_normal"):
        return None
    topo = ctx.topology(body)
    room = clearance(topo, f, point)
    if room is None:
        info = ctx.face_info(body, f.get("index"))
        room = clearance(topo, f, point, info) if info is not None else None
    if room is None or room <= 2 * POINT_TOL_MM or _locate(ctx, body, f, point) != INSIDE:
        return None
    return list(point) if _only_face_at(ctx, body, f, point) else None


def _nurbs_pick_matches(pick: dict, hits: List[dict], undescribed: int, want_area: float) -> bool:
    """A Fusion NURBS face against the one analytic face SolidCraft has at the point. SolidCraft reads the same face as a
    torus or a plane and its area differs by a fraction of a percent, so the area is compared to 1 %."""
    nurbs = "nurbs" in (pick.get("surface") or "").lower()
    return nurbs and not undescribed and len(hits) == 1 and abs(hits[0]["area"] - want_area) <= NURBS_AREA_REL * want_area


def _plane_distance_from_edges(topo: dict, f: dict, p: Sequence[float]) -> Optional[float]:
    """Distance from p to a plane that body_topology gives without a normal: the normal is the largest cross product of
    two vectors between points of the face's boundary edges."""
    if surface_kind(f.get("surface_type")) != "plane" or not f.get("point"):
        return None
    points = [q for e in boundary_edges(topo, f) for q in (e["start"], e["mid"], e["end"])]
    best, normal = 0.0, None
    for q in points[1:]:
        for r in points[2:]:
            n = cross(sub(q, points[0]), sub(r, points[0]))
            if norm(n) > best:
                best, normal = norm(n), n
    if normal is None or best < POINT_TOL_MM ** 2:
        return None
    return abs(dot(sub(p, f["point"]), unit(normal)))


def _nearest_is_the_match(ctx, body: str, hits: List[dict], matching: List[dict], p: Sequence[float]) -> bool:
    """SolidCraft snaps to the nearest face. The pick point is the point of a face Fusion read, so it lies on that face
    to within rounding. Another face 1e-3 mm away does not take it. Every face that could be near must have a distance."""
    if len(matching) != 1:
        return False
    d = face_distance(matching[0], p)
    if d is None or d > ON_SURFACE_MM:
        return False
    topo = ctx.topology(body)
    others = [f for f in topo.get("faces", []) if f is not matching[0] and (f in hits or face_distance(f, p) is None)]
    distances = [face_distance(f, p) for f in others]
    distances = [_plane_distance_from_edges(topo, f, p) if x is None else x for f, x in zip(others, distances)]
    return all(x is not None and x >= NEAREST_MARGIN * max(d, ON_SURFACE_MM) for x in distances)


def resolve_face(ctx, pick: dict) -> List[float]:
    """The world point in mm of a face pick, after its face in SolidCraft was found with the same type and area.

    A point on the edge between two faces names both of them. When exactly one of them has the recorded type and area, the
    centroid of that face is sent instead, if it lies inside the face and on no other face.
    """
    body = _owner(ctx, pick)
    p = _point(pick)
    want_kind = surface_kind(pick.get("surface"))
    want_area = pick.get("area_cm2", 0.0) * 100.0
    hits, undescribed = _faces_at(ctx, body, p)
    if not hits:
        raise Unresolved(f"no face of {body} lies at {p}")
    if _nurbs_pick_matches(pick, hits, undescribed, want_area):
        return p
    failed = next((f for f in hits if not _matches(f, want_kind, want_area)), None)
    if failed is None:
        return p
    matching = [f for f in hits if _matches(f, want_kind, want_area)]
    inside = _clear_point_in(ctx, body, matching[0]) if len(matching) == 1 and not undescribed else None
    if inside is not None:
        return inside
    if _nearest_is_the_match(ctx, body, hits, matching, p):
        return p
    kind = surface_kind(failed.get("surface_type"))
    if kind != want_kind:
        raise Unresolved(f"the face of {body} at {p} is a {kind}, the Fusion pick a {want_kind}")
    raise Unresolved(f"the face of {body} at {p} has area {failed['area']:.6g} mm2, the Fusion pick {want_area:.6g} mm2")
