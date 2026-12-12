"""SolidCraft's body_topology: the kinds of its faces and edges, and the distance from a point to each of them."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from .vectors import dot, norm, sub, unit

POINT_TOL_MM = 0.01


def surface_kind(name: Optional[str]) -> str:
    """plane, cylinder, cone, sphere, torus or other, from a Fusion surface type or a SolidCraft surface_type."""
    text = (name or "").lower()
    if text.startswith("elliptical"):
        return "other"
    for kind in ("plane", "cylinder", "cone", "sphere", "torus"):
        if text.startswith(kind):
            return kind
    return "other"


def _axial_radial(p: Sequence[float], origin: Sequence[float], axis: Sequence[float]):
    v = sub(p, origin)
    axis = unit(axis)
    h = dot(v, axis)
    return h, norm([x - h * a for x, a in zip(v, axis)])


def face_distance(face: dict, p: Sequence[float]) -> Optional[float]:
    """Distance from p to the surface of the face, or None when the topology does not describe that surface."""
    kind = surface_kind(face.get("surface_type"))
    if kind == "plane" and face.get("plane_normal"):
        on = face.get("point") or face.get("centroid")
        return abs(dot(sub(p, on), unit(face["plane_normal"])))
    if kind == "cylinder" and face.get("cylinder"):
        c = face["cylinder"]
        return abs(_axial_radial(p, c["origin"], c["axis"])[1] - c["radius"])
    if kind == "sphere" and face.get("sphere"):
        s = face["sphere"]
        return abs(norm(sub(p, s["center"])) - s["radius"])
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
    ab = sub(b, a)
    length2 = dot(ab, ab)
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, dot(sub(p, a), ab) / length2))
    return norm(sub(p, [x + t * d for x, d in zip(a, ab)]))


def is_straight(edge: dict) -> bool:
    chord = norm(sub(edge["end"], edge["start"]))
    return edge["length"] > 0 and abs(chord - edge["length"]) <= 1e-6 * edge["length"]


def is_seam(edge: dict) -> bool:
    """An edge with the same face on both sides: the seam of a closed surface, which Fusion bodies do not have."""
    return "|" not in edge.get("name", "|")


def seam_count(session, body: dict) -> int:
    """SolidCraft's seam edges of a measured body. Only a closed curved face has one, so a body of planes needs no
    topology."""
    types = body.get("face_types")
    if isinstance(types, dict) and set(types) <= {"plane"}:
        return 0
    return sum(1 for e in session.topology(body["name"]).get("edges", []) if is_seam(e))


def _circle_distance(edge: dict, faces_by_name: dict, p: Sequence[float]) -> Optional[float]:
    """Distance from p to the circle of a curved edge that bounds a cylinder face, or None."""
    for face_name in edge.get("name", "").split("|"):
        c = (faces_by_name.get(face_name) or {}).get("cylinder")
        if not c:
            continue
        axis = unit(c["axis"])
        h_edge, r_start = _axial_radial(edge["start"], c["origin"], axis)
        h_mid, r_mid = _axial_radial(edge["mid"], c["origin"], axis)
        tol = POINT_TOL_MM
        if abs(h_edge - h_mid) > tol or abs(r_start - c["radius"]) > tol or abs(r_mid - c["radius"]) > tol:
            continue
        h, r = _axial_radial(p, c["origin"], axis)
        return math.hypot(h - h_edge, r - c["radius"])
    return None


def edge_distance(edge: dict, faces_by_name: dict, p: Sequence[float]) -> float:
    if is_straight(edge):
        return _segment_distance(p, edge["start"], edge["end"])
    circle = _circle_distance(edge, faces_by_name, p)
    mid = norm(sub(p, edge["mid"]))
    return mid if circle is None else min(circle, mid)


def edges_at(ctx, body: str, point_mm_: Sequence[float]) -> List[dict]:
    """The edges of the SolidCraft body that lie at the point (a projected sketch curve's source)."""
    topo = ctx.topology(body)
    faces_by_name = {f.get("name"): f for f in topo.get("faces", [])}
    return [e for e in topo.get("edges", [])
            if not is_seam(e) and edge_distance(e, faces_by_name, point_mm_) <= POINT_TOL_MM]
