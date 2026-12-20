"""Face picks: a Fusion face as a world point that SolidCraft snaps to the face with the recorded type and area.

Three cases resolve although a face at the point has another type or area: a planar face with an exact boundary that lacks
the point is not counted; a Fusion NURBS face matches the one analytic face at the point within 1 % of its area; and a
point on the edge between two faces is replaced by the centroid of the one face that matches.
"""

from __future__ import annotations

from typing import List, Optional, Sequence

from .face_region import INSIDE, OUTSIDE, UNKNOWN, clearance, locate
from .pick_base import Unresolved, _close, _owner, _point
from .topology import POINT_TOL_MM, face_distance, surface_kind

NURBS_AREA_REL = 1e-2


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
    kind = surface_kind(failed.get("surface_type"))
    if kind != want_kind:
        raise Unresolved(f"the face of {body} at {p} is a {kind}, the Fusion pick a {want_kind}")
    raise Unresolved(f"the face of {body} at {p} has area {failed['area']:.6g} mm2, the Fusion pick {want_area:.6g} mm2")
