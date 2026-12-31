"""The chains of the sketch curves that a rib or a web picks, and the free ends of a chain in the world. This module
registers no mapper."""

from __future__ import annotations

import math
from typing import List, NamedTuple, Optional

from ..context import FeatureContext
from ..curve_match import curve_ends, curve_points
from ..sketch_geometry import TOL
from ..units import point_mm
from ..vectors import cross, sub, unit

SAMPLES = 256
MAX_STEPS = 100
REACHED_MM = 1e-3


class FreeEnd(NamedTuple):
    """The end of a chain: its point in mm, the direction in which the chain leaves it, and the direction across the
    chain in the sketch plane."""

    point: List[float]
    outward: List[float]
    sideways: List[float]


def _joined(a: dict, b: dict) -> bool:
    return any(math.dist(p[:2], q[:2]) < TOL for p in curve_ends(a) or [] for q in curve_ends(b) or [])


def chains(curves: List[dict]) -> List[List[dict]]:
    """The curves in groups that are joined end to end. Fusion lists the curves of each chain together, in order."""
    found: List[List[dict]] = []
    for curve in curves:
        if found and _joined(found[-1][-1], curve):
            found[-1].append(curve)
        else:
            found.append([curve])
    return found


def _rotated(transform: List[float], v: List[float]) -> List[float]:
    return [sum(transform[4 * row + col] * v[col] for col in range(3)) for row in range(3)]


def _free_end(transform: List[float], curve: dict, joined_to: Optional[dict], last: bool) -> Optional[FreeEnd]:
    """The end of `curve` that does not meet `joined_to`. A curve on its own has its second end when `last` is set."""
    points = curve_points(curve, SAMPLES)
    if not points or not curve_ends(curve):
        return None
    at_second = last if joined_to is None else any(math.dist(points[0], q[:2]) < TOL for q in curve_ends(joined_to) or [])
    if at_second:
        points = points[::-1]
    end, inside = ([p[0], p[1], 0.0] for p in points[:2])
    world = [a + b for a, b in zip(_rotated(transform, end), (transform[3], transform[7], transform[11]))]
    outward = unit(_rotated(transform, sub(end, inside)))
    normal = [transform[2], transform[6], transform[10]]
    return FreeEnd(point_mm(world), outward, unit(cross(normal, outward)))


def free_ends(ctx: FeatureContext, sketch_index: int, chain: List[dict]) -> List[FreeEnd]:
    """The start and the end of a chain, or an empty list when an end is not known."""
    transform = ctx.bundle.sketch(sketch_index)["transform"]
    several = len(chain) > 1
    start = _free_end(transform, chain[0], chain[1] if several else None, False)
    end = _free_end(transform, chain[-1], chain[-2] if several else None, True)
    return [start, end] if start and end else []


def reach(ctx: FeatureContext, body: str, end: FreeEnd, half_width: float, limit: float) -> Optional[float]:
    """How far in mm the end must go before a band of 2 * half_width around it is inside the body at the centre and at
    both sides. None when it does not get there within `limit` mm.

    Each ray moves on by the distance to the body, which never takes it past the surface."""
    starts = [[p + side * half_width * s for p, s in zip(end.point, end.sideways)] for side in (-1, 0, 1)]
    travel = [0.0] * len(starts)
    for _ in range(MAX_STEPS):
        points = [[p + t * d for p, d in zip(start, end.outward)] for start, t in zip(starts, travel)]
        distances = ctx.session.distances(body, points)
        if max(distances) <= REACHED_MM:
            return max(travel)
        travel = [t + max(d, 0.0) for t, d in zip(travel, distances)]
        if max(travel) > limit:
            break
    return None
