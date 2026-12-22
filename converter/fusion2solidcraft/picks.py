"""Picks: Fusion faces and edges as world points, checked against SolidCraft's body_topology, and bodies by token.

SolidCraft snaps a picked point to the nearest face or edge. Before a point goes to SolidCraft, the converter finds
every face or edge of the owner body that the point lies on. The pick resolves only when each of them has the type and
the area or length that Fusion recorded, so a point that could snap to another face or edge is never sent.
Face picks have three exceptions to this, in face_pick.py.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from .face_pick import resolve_face
from .pick_base import Unresolved, _close, _owner, _point
from .topology import POINT_TOL_MM, edge_distance, is_seam, is_straight
from .units import cm_to_mm
from .vectors import dot, norm, sub

__all__ = ["Unresolved", "curve_kind", "resolve_bodies", "resolve_body", "resolve_edge", "resolve_face", "resolve_profile",
           "sketch_point_mm"]


def curve_kind(name: Optional[str]) -> str:
    """line or curve, from a Fusion curve type."""
    text = (name or "").lower()
    return "line" if "line" in text and "spline" not in text else "curve"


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


def _picked_body(ctx, pick: dict) -> str:
    """The map token of a picked body: its native token, else the body with its component and Fusion name."""
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return token
    name = pick.get("name")
    if name:
        found = ctx.bodies.find(pick.get("component"), name)
        if found is not None:
            return found
    raise Unresolved(f"the body {name or token!r} is not in SolidCraft")


def resolve_body(ctx, pick: dict) -> str:
    """The SolidCraft name of a picked body. Of a body with several lumps, the first one."""
    return ctx.bodies.sc_name(_picked_body(ctx, pick))


def resolve_bodies(ctx, picks: List[dict]) -> List[str]:
    """The SolidCraft names of the picked bodies, with every lump of each."""
    return [name for pick in picks for name in ctx.bodies.sc_names(_picked_body(ctx, pick))]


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
