"""Whether a point lies on a planar face of SolidCraft's body_topology, from the face's boundary edges.

A plane or cylinder is infinite, so the distance from a point to it says nothing about the face: a second face on the
same plane counts as a hit although it lies elsewhere on the body. The boundary of a face is known only as the edges
that name it. A face is judged only when all of its boundary edges are straight, so the loop is exact; any other face
stays a hit.
"""

from __future__ import annotations

from typing import List, Optional, Sequence

from .topology import POINT_TOL_MM, edge_distance, is_straight
from .vectors import cross, dot, sub, unit

OUTSIDE, INSIDE, ON_BOUNDARY, UNKNOWN = "outside", "inside", "boundary", "unknown"


def _base(name: str) -> str:
    """A face name without the ~n suffix that body_topology adds to a face's second and later uses of an edge."""
    return name.split("~")[0]


def boundary_edges(topo: dict, face: dict) -> List[dict]:
    name = face.get("name")
    if not name:
        return []
    base = _base(name)
    return [e for e in topo.get("edges", []) if base in {_base(t) for t in e.get("name", "").split("|")}]


def _is_closed(edges: Sequence[dict]) -> bool:
    """Every vertex of the boundary is the end of an even number of its edges, so no edge of the loop is missing."""
    ends = {}
    for e in edges:
        for q in (e["start"], e["end"]):
            key = tuple(round(c, 3) for c in q)
            ends[key] = ends.get(key, 0) + 1
    return all(n % 2 == 0 for n in ends.values())


def _straight_loop(edges: Sequence[dict]) -> bool:
    return len(edges) >= 3 and all(is_straight(e) for e in edges) and _is_closed(edges)


def _plane_basis(normal: Sequence[float]):
    n = unit(normal)
    seed = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    u = unit(cross(n, seed))
    return u, cross(n, u)


def _crossings(point2: Sequence[float], loops2: Sequence[Sequence[Sequence[float]]]) -> int:
    count = 0
    px, py = point2
    for a, b in loops2:
        if (a[1] > py) != (b[1] > py):
            x = a[0] + (py - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > px:
                count += 1
    return count


def locate(topo: dict, face: dict, p: Sequence[float]) -> str:
    """OUTSIDE, INSIDE or ON_BOUNDARY (within POINT_TOL_MM of an edge) for a planar face with straight edges, else
    UNKNOWN."""
    normal = face.get("plane_normal")
    edges = boundary_edges(topo, face)
    if not normal or not _straight_loop(edges):
        return UNKNOWN
    if min(edge_distance(e, {}, p) for e in edges) <= POINT_TOL_MM:
        return ON_BOUNDARY
    u, v = _plane_basis(normal)
    origin = edges[0]["start"]

    def flat(q):
        d = sub(q, origin)
        return [dot(d, u), dot(d, v)]

    segments = [(flat(e["start"]), flat(e["end"])) for e in edges]
    return INSIDE if _crossings(flat(p), segments) % 2 else OUTSIDE


def clearance(topo: dict, face: dict, p: Sequence[float]) -> Optional[float]:
    """The distance from p to the nearest boundary edge of a face whose edges are all straight, else None."""
    edges = boundary_edges(topo, face)
    if not _straight_loop(edges):
        return None
    return min(edge_distance(e, {}, p) for e in edges)
