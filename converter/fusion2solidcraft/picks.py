"""Picks: Fusion faces and edges as world points, checked against SolidCraft's body_topology, and bodies by token.

SolidCraft snaps a picked point to the nearest face or edge. Before a point goes to SolidCraft, the converter finds
every face or edge of the owner body that the point lies on. The pick resolves only when each of them has the type and
the area or length that Fusion recorded, so a point that could snap to another face or edge is never sent.
Three cases are an exception for a face pick: a planar face with straight edges that lacks the point is not counted;
a Fusion NURBS face matches the one analytic face at the point within 1 % of its area; and a point on the edge between
two faces is replaced by the centroid of the one face that matches.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from .face_region import INSIDE, OUTSIDE, UNKNOWN, clearance, locate
from .topology import POINT_TOL_MM, edge_distance, face_distance, is_seam, is_straight, surface_kind
from .units import cm_to_mm, point_mm
from .vectors import dot, norm, sub

SIZE_REL = 1e-3
NURBS_AREA_REL = 1e-2


class Unresolved(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def curve_kind(name: Optional[str]) -> str:
    """line or curve, from a Fusion curve type."""
    text = (name or "").lower()
    return "line" if "line" in text and "spline" not in text else "curve"


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= SIZE_REL * max(abs(b), 1e-9)


def _owner(ctx, pick: dict) -> str:
    token = pick.get("body_token")
    if not token or not ctx.bodies.has(token):
        raise Unresolved(f"the {pick.get('kind')} pick belongs to a body that is not in SolidCraft")
    return ctx.bodies.sc_name(token)


def _point(pick: dict) -> List[float]:
    point = pick.get("point_cm")
    if not isinstance(point, list) or len(point) != 3:
        raise Unresolved(f"the {pick.get('kind')} pick has no world point")
    return point_mm(point)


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


def resolve_edge(ctx, pick: dict) -> List[float]:
    """The world point in mm of an edge pick, after its edge in SolidCraft was found with the same type and length."""
    body = _owner(ctx, pick)
    p = _point(pick)
    topo = ctx.topology(body)
    faces_by_name = {f.get("name"): f for f in topo.get("faces", [])}
    hits = [e for e in topo.get("edges", []) if not is_seam(e) and edge_distance(e, faces_by_name, p) <= POINT_TOL_MM]
    if not hits:
        raise Unresolved(f"no edge of {body} lies at {p}")
    want_kind = curve_kind(pick.get("curve"))
    want_length = cm_to_mm(pick.get("length_cm", 0.0))
    for e in hits:
        kind = "line" if is_straight(e) else "curve"
        if kind != want_kind:
            raise Unresolved(f"the edge of {body} at {p} is a {kind}, the Fusion pick a {want_kind}")
        if not _close(e["length"], want_length):
            raise Unresolved(
                f"the edge of {body} at {p} has length {e['length']:.6g} mm, the Fusion pick {want_length:.6g} mm"
            )
    return p


def resolve_body(ctx, pick: dict) -> str:
    """The SolidCraft name of a picked body: by its native token, else by its component and Fusion name."""
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return ctx.bodies.sc_name(token)
    name = pick.get("name")
    if name:
        found = ctx.bodies.find(pick.get("component"), name)
        if found is not None:
            return ctx.bodies.sc_name(found)
    raise Unresolved(f"the body {name or token!r} is not in SolidCraft")


def sketch_point_mm(transform: Sequence[float], world_cm: Sequence[float]) -> List[float]:
    """A world point (cm) in the space of a sketch (mm), from the sketch record's 16-number row-major transform."""
    x_axis, y_axis = [transform[0], transform[4], transform[8]], [transform[1], transform[5], transform[9]]
    v = sub(world_cm, [transform[3], transform[7], transform[11]])
    return [cm_to_mm(dot(v, x_axis) / dot(x_axis, x_axis)), cm_to_mm(dot(v, y_axis) / dot(y_axis, y_axis))]


def resolve_profile(ctx, pick: dict) -> int:
    """The SolidCraft region index of a profile pick.

    Fusion records the region's area centroid and area, and SolidCraft's sketch.inspect gives the same two values for
    each region. The region with that area whose centroid is at the point is taken. The centroid of a concave region
    can lie outside it, so with no centroid at the point the region is taken by its area alone, when only one region of
    the sketch has that area.
    """
    index = pick.get("sketch_index")
    name = ctx.sketches.get(index)
    point = pick.get("point_cm")
    if name is None or not isinstance(point, list) or len(point) != 3 or pick.get("area_cm2") is None:
        raise Unresolved(f"the profile pick of sketch {index} is incomplete or its sketch is not in SolidCraft")
    local = sketch_point_mm(ctx.bundle.sketch(index)["transform"], point)
    want = pick["area_cm2"] * 100.0
    same_area = [p for p in ctx.session.sketch_profiles(name) if _close(p["area_mm2"], want)]
    if not same_area:
        raise Unresolved(f"no region of sketch {name} has the area {want:.6g} mm2")
    tol = max(POINT_TOL_MM, 1e-3 * math.sqrt(want))
    at_point = [p for p in same_area if norm(sub(p["centroid_sketch"], local)) <= tol]
    if len(at_point) == 1:
        return at_point[0]["index"]
    if not at_point and len(same_area) == 1:
        return same_area[0]["index"]
    raise Unresolved(f"{len(at_point) or len(same_area)} regions of sketch {name} match the profile at {local}")
