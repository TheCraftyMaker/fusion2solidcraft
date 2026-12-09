"""Picks: Fusion faces and edges as world points, checked against SolidCraft's body_topology, and bodies by token.

SolidCraft snaps a picked point to the nearest face or edge. Before a point goes to SolidCraft, the converter finds
every face or edge of the owner body that the point lies on. The pick resolves only when each of them has the type and
the area or length that Fusion recorded, so a point that could snap to another face or edge is never sent.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from .units import cm_to_mm, point_mm

POINT_TOL_MM = 0.01
SIZE_REL = 1e-3


class Unresolved(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _sub(a: Sequence[float], b: Sequence[float]) -> List[float]:
    return [x - y for x, y in zip(a, b)]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _norm(a: Sequence[float]) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: Sequence[float]) -> List[float]:
    n = _norm(a) or 1.0
    return [x / n for x in a]


def _axial_radial(p: Sequence[float], origin: Sequence[float], axis: Sequence[float]):
    v = _sub(p, origin)
    axis = _unit(axis)
    h = _dot(v, axis)
    return h, _norm([x - h * a for x, a in zip(v, axis)])


def surface_kind(name: Optional[str]) -> str:
    """plane, cylinder, cone, sphere, torus or other, from a Fusion surface type or a SolidCraft surface_type."""
    text = (name or "").lower()
    if text.startswith("elliptical"):
        return "other"
    for kind in ("plane", "cylinder", "cone", "sphere", "torus"):
        if text.startswith(kind):
            return kind
    return "other"


def curve_kind(name: Optional[str]) -> str:
    """line or curve, from a Fusion curve type."""
    text = (name or "").lower()
    return "line" if "line" in text and "spline" not in text else "curve"


def _face_distance(face: dict, p: Sequence[float]) -> Optional[float]:
    """Distance from p to the surface of the face, or None when the topology does not describe that surface."""
    kind = surface_kind(face.get("surface_type"))
    if kind == "plane" and face.get("plane_normal"):
        on = face.get("point") or face.get("centroid")
        return abs(_dot(_sub(p, on), _unit(face["plane_normal"])))
    if kind == "cylinder" and face.get("cylinder"):
        c = face["cylinder"]
        return abs(_axial_radial(p, c["origin"], c["axis"])[1] - c["radius"])
    if kind == "sphere" and face.get("sphere"):
        s = face["sphere"]
        return abs(_norm(_sub(p, s["center"])) - s["radius"])
    if kind == "cone" and face.get("cone"):
        c = face["cone"]
        h, r = _axial_radial(p, c["apex"], c["axis"])
        a = math.radians(c["half_angle_deg"])
        return abs(r * math.cos(a) - abs(h) * math.sin(a))
    if kind == "torus" and face.get("torus"):
        t = face["torus"]
        h, r = _axial_radial(p, t["center"], t["axis"])
        return abs(math.hypot(r - t["major"], h) - t["minor"])
    return None


def _segment_distance(p: Sequence[float], a: Sequence[float], b: Sequence[float]) -> float:
    ab = _sub(b, a)
    length2 = _dot(ab, ab)
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, _dot(_sub(p, a), ab) / length2))
    return _norm(_sub(p, [x + t * d for x, d in zip(a, ab)]))


def _is_straight(edge: dict) -> bool:
    chord = _norm(_sub(edge["end"], edge["start"]))
    return edge["length"] > 0 and abs(chord - edge["length"]) <= 1e-6 * edge["length"]


def is_seam(edge: dict) -> bool:
    """An edge with the same face on both sides: the seam of a closed surface, which Fusion bodies do not have."""
    return "|" not in edge.get("name", "|")


def _circle_distance(edge: dict, faces_by_name: dict, p: Sequence[float]) -> Optional[float]:
    """Distance from p to the circle of a curved edge that bounds a cylinder face, or None."""
    for face_name in edge.get("name", "").split("|"):
        c = (faces_by_name.get(face_name) or {}).get("cylinder")
        if not c:
            continue
        axis = _unit(c["axis"])
        h_edge, r_start = _axial_radial(edge["start"], c["origin"], axis)
        h_mid, r_mid = _axial_radial(edge["mid"], c["origin"], axis)
        tol = POINT_TOL_MM
        if abs(h_edge - h_mid) > tol or abs(r_start - c["radius"]) > tol or abs(r_mid - c["radius"]) > tol:
            continue
        h, r = _axial_radial(p, c["origin"], axis)
        return math.hypot(h - h_edge, r - c["radius"])
    return None


def _edge_distance(edge: dict, faces_by_name: dict, p: Sequence[float]) -> float:
    if _is_straight(edge):
        return _segment_distance(p, edge["start"], edge["end"])
    circle = _circle_distance(edge, faces_by_name, p)
    mid = _norm(_sub(p, edge["mid"]))
    return mid if circle is None else min(circle, mid)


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


def resolve_face(ctx, pick: dict) -> List[float]:
    """The world point in mm of a face pick, after its face in SolidCraft was found with the same type and area."""
    body = _owner(ctx, pick)
    p = _point(pick)
    want_kind = surface_kind(pick.get("surface"))
    want_area = pick.get("area_cm2", 0.0) * 100.0
    hits = []
    for f in ctx.topology(body).get("faces", []):
        d = _face_distance(f, p)
        if d is not None and d <= POINT_TOL_MM:
            hits.append(f)
    if not hits:
        raise Unresolved(f"no face of {body} lies at {p}")
    for f in hits:
        kind = surface_kind(f.get("surface_type"))
        if kind != want_kind:
            raise Unresolved(f"the face of {body} at {p} is a {kind}, the Fusion pick a {want_kind}")
        if not _close(f["area"], want_area):
            raise Unresolved(f"the face of {body} at {p} has area {f['area']:.6g} mm2, the Fusion pick {want_area:.6g} mm2")
    return p


def resolve_edge(ctx, pick: dict) -> List[float]:
    """The world point in mm of an edge pick, after its edge in SolidCraft was found with the same type and length."""
    body = _owner(ctx, pick)
    p = _point(pick)
    topo = ctx.topology(body)
    faces_by_name = {f.get("name"): f for f in topo.get("faces", [])}
    hits = [e for e in topo.get("edges", []) if not is_seam(e) and _edge_distance(e, faces_by_name, p) <= POINT_TOL_MM]
    if not hits:
        raise Unresolved(f"no edge of {body} lies at {p}")
    want_kind = curve_kind(pick.get("curve"))
    want_length = cm_to_mm(pick.get("length_cm", 0.0))
    for e in hits:
        kind = "line" if _is_straight(e) else "curve"
        if kind != want_kind:
            raise Unresolved(f"the edge of {body} at {p} is a {kind}, the Fusion pick a {want_kind}")
        if not _close(e["length"], want_length):
            raise Unresolved(
                f"the edge of {body} at {p} has length {e['length']:.6g} mm, the Fusion pick {want_length:.6g} mm"
            )
    return p


def edge_at(ctx, body: str, point_mm_: Sequence[float]) -> bool:
    """True when an edge of the SolidCraft body lies at the point (a projected sketch curve's source)."""
    topo = ctx.topology(body)
    faces_by_name = {f.get("name"): f for f in topo.get("faces", [])}
    return any(
        not is_seam(e) and _edge_distance(e, faces_by_name, point_mm_) <= POINT_TOL_MM for e in topo.get("edges", [])
    )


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
    v = _sub(world_cm, [transform[3], transform[7], transform[11]])
    return [cm_to_mm(_dot(v, x_axis) / _dot(x_axis, x_axis)), cm_to_mm(_dot(v, y_axis) / _dot(y_axis, y_axis))]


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
    at_point = [p for p in same_area if _norm(_sub(p["centroid_sketch"], local)) <= tol]
    if len(at_point) == 1:
        return at_point[0]["index"]
    if not at_point and len(same_area) == 1:
        return same_area[0]["index"]
    raise Unresolved(f"{len(at_point) or len(same_area)} regions of sketch {name} match the profile at {local}")
