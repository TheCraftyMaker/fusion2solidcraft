"""Whether a point lies on a planar face of SolidCraft's body_topology, from the face's boundary edges.

A plane or cylinder is infinite, so the distance from a point to it says nothing about the face: a second face on the
same plane counts as a hit although it lies elsewhere on the body. The boundary of a face is known only as the edges
that name it. A face is judged only when its boundary is exact: all edges are straight, or inspect.face_kernel_info
(SolidCraft 0.63) confirms the edge count and that every curved edge is a circle, which start, mid and end define. Any
other face stays a hit.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence

from .topology import POINT_TOL_MM, edge_distance, is_straight
from .vectors import cross, dot, norm, sub, unit

OUTSIDE, INSIDE, ON_BOUNDARY, UNKNOWN = "outside", "inside", "boundary", "unknown"
ARC_SAG_MM = 0.001
MAX_ARC_STEPS = 4000
LENGTH_REL = 1e-3


def _base(name: str) -> str:
    """A face name without the ~n suffix that body_topology adds to a face's second and later uses of an edge."""
    return name.split("~")[0]


def boundary_edges(topo: dict, face: dict) -> List[dict]:
    name = face.get("name")
    if not name:
        return []
    base = _base(name)
    return [e for e in topo.get("edges", []) if base in {_base(t) for t in e.get("name", "").split("|")}]


def _snap_ends(edges: Sequence[dict]):
    """The ends of the boundary edges, each moved to one point per vertex, or None when a vertex is the end of an odd
    number of edges, so an edge of the loop is missing. The kernel joins edges within its own tolerance, a few microns,
    so ends within POINT_TOL_MM are one vertex."""
    vertices, uses = [], []
    snapped = []
    for e in edges:
        pair = []
        for q in (e["start"], e["end"]):
            for i, v in enumerate(vertices):
                if norm(sub(q, v)) <= POINT_TOL_MM:
                    uses[i] += 1
                    pair.append(v)
                    break
            else:
                vertices.append(list(q))
                uses.append(1)
                pair.append(vertices[-1])
        snapped.append(pair)
    return snapped if all(n % 2 == 0 for n in uses) else None


def _info_agrees(face: dict, edges: Sequence[dict], info: dict) -> bool:
    """The kernel counts the edges of the face, its lines and circles are the straight and the curved edges here, and its
    area is the area of the face."""
    counts = {c.get("curve"): c.get("count", 0) for c in info.get("edge_curves", [])}
    straight = sum(1 for e in edges if is_straight(e))
    area_ok = info.get("area") is None or abs(info["area"] - face["area"]) <= LENGTH_REL * max(face["area"], 1e-9)
    return (area_ok and info.get("kind") == "plane" and info.get("edges") == len(edges) and set(counts) <= {"line", "circle"}
            and counts.get("line", 0) == straight and counts.get("circle", 0) == len(edges) - straight)


def _circle_centre(a, b, c) -> Optional[List[float]]:
    """The centre of the circle through three points, or None when they are in line."""
    u, v = sub(b, a), sub(c, a)
    w = cross(u, v)
    w2 = dot(w, w)
    if w2 <= 1e-18:
        return None
    offset = [(dot(v, v) * p + dot(u, u) * q) / (2 * w2) for p, q in zip(cross(w, u), cross(v, w))]
    return [x + y for x, y in zip(a, offset)]


def _arc_points(edge: dict, normal: Sequence[float]) -> Optional[List[List[float]]]:
    """Points along a circular edge of a face with this normal, from start through mid to end, with chords within
    ARC_SAG_MM. A closed circle has its start and end at one point and its mid opposite. None when the edge is not the
    circle its points suggest: its length differs from the arc length, or the chords would be too many."""
    a, b, c = edge["start"], edge["mid"], edge["end"]
    closed = norm(sub(a, c)) <= POINT_TOL_MM
    centre = [(x + y) / 2 for x, y in zip(a, b)] if closed else _circle_centre(a, b, c)
    if centre is None:
        return None
    n = unit(normal)
    radius = norm(sub(a, centre))
    e1 = unit(sub(a, centre))
    e2 = cross(n, e1)
    if closed:
        sweep = 2 * math.pi
    else:
        def angle(q):
            d = sub(q, centre)
            return math.atan2(dot(d, e2), dot(d, e1)) % (2 * math.pi)

        sweep = angle(c) if angle(b) < angle(c) else angle(c) - 2 * math.pi
    if abs(radius * abs(sweep) - edge["length"]) > LENGTH_REL * edge["length"]:
        return None
    step = 2 * math.acos(max(-1.0, 1 - ARC_SAG_MM / max(radius, ARC_SAG_MM)))
    count = max(2, math.ceil(abs(sweep) / step))
    if count > MAX_ARC_STEPS:
        return None
    return [[centre[i] + radius * (math.cos(sweep * k / count) * e1[i] + math.sin(sweep * k / count) * e2[i])
             for i in range(3)] for k in range(count + 1)]


def _segments(topo: dict, face: dict, info: Optional[dict]):
    """The boundary of a planar face as 3D segments, or None when it is not exact."""
    edges = boundary_edges(topo, face)
    ends = _snap_ends(edges) if edges and face.get("plane_normal") else None
    if ends is None:
        return None
    if info is not None and not _info_agrees(face, edges, info):
        return None
    curved = [e for e in edges if not is_straight(e)]
    if curved and info is None:
        return None
    if info is None and len(edges) < 3:
        return None
    segments = []
    for e, (first, last) in zip(edges, ends):
        points = _arc_points(e, face["plane_normal"]) if e in curved else [first, last]
        if points is None:
            return None
        points = [first, *points[1:-1], last]
        segments.extend(zip(points, points[1:]))
    return segments


def _plane_basis(normal: Sequence[float]):
    n = unit(normal)
    seed = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    u = unit(cross(n, seed))
    return u, cross(n, u)


def _segment_gap(p: Sequence[float], a: Sequence[float], b: Sequence[float]) -> float:
    return edge_distance({"start": a, "end": b, "mid": a, "length": norm(sub(b, a))}, {}, p)


def _crossings(point2: Sequence[float], segments2) -> int:
    count = 0
    px, py = point2
    for a, b in segments2:
        if (a[1] > py) != (b[1] > py):
            x = a[0] + (py - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > px:
                count += 1
    return count


def locate(topo: dict, face: dict, p: Sequence[float], info: Optional[dict] = None) -> str:
    """OUTSIDE, INSIDE or ON_BOUNDARY (within POINT_TOL_MM of an edge) for a planar face whose boundary is exact, else
    UNKNOWN. `info` is inspect.face_kernel_info of the face, when SolidCraft gave it."""
    segments = _segments(topo, face, info)
    if segments is None:
        return UNKNOWN
    slack = POINT_TOL_MM + (ARC_SAG_MM if info is not None else 0.0)
    if min(_segment_gap(p, a, b) for a, b in segments) <= slack:
        return ON_BOUNDARY
    u, v = _plane_basis(face["plane_normal"])
    origin = segments[0][0]

    def flat(q):
        d = sub(q, origin)
        return [dot(d, u), dot(d, v)]

    return INSIDE if _crossings(flat(p), [(flat(a), flat(b)) for a, b in segments]) % 2 else OUTSIDE


def clearance(topo: dict, face: dict, p: Sequence[float], info: Optional[dict] = None) -> Optional[float]:
    """The distance from p to the nearest boundary edge of a face whose boundary is exact, else None."""
    segments = _segments(topo, face, info)
    if segments is None:
        return None
    return min(_segment_gap(p, a, b) for a, b in segments)
