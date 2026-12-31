"""Places of the entities that a bundle sketch record names, in cm, and the curves that lie at a given place."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Set

from .curve_match import curve_ends
from .sketch_geometry import norm_type, side_point

SAME_PLACE = 1e-6  # cm


def entity_point(entity: str, sketch: dict) -> Optional[List[float]]:
    """The recorded place of a point entity (`c1.end`, `p0`, `origin`), or None for a curve or an unknown entity."""
    if entity == "origin":
        return [0.0, 0.0]
    base, dot, tail = entity.partition(".")
    if not dot:
        return next((p["geometry"][:2] for p in sketch["points"] if p["id"] == base), None)
    curve = next((c for c in sketch["curves"] if c["id"] == base), None)
    if curve is None:
        return None
    g = curve["geometry"]
    if tail in g:
        return g[tail][:2]
    ends = [g["control_points"][0], g["control_points"][-1]] if g.get("control_points") else None
    return ends[tail == "end"][:2] if ends and tail in ("start", "end") else None


def polygon_lines(vertices: List[str], sketch: dict) -> Optional[List[str]]:
    """The lines between consecutive vertices of a polygon, or None when a side is not one line."""
    places = [entity_point(v, sketch) for v in vertices]
    if len(places) < 3 or None in places:
        return None
    lines = [(c["id"], c["geometry"]) for c in sketch["curves"] if norm_type(c["type"]) == "line"]
    sides = []
    for a, b in zip(places, places[1:] + places[:1]):
        side = [cid for cid, g in lines if _joins(g, a, b)]
        if len(side) != 1:
            return None
        sides.append(side[0])
    return sides


def _joins(g: dict, a, b) -> bool:
    ends = g["start"][:2], g["end"][:2]
    return any(math.dist(p, a) <= SAME_PLACE and math.dist(q, b) <= SAME_PLACE for p, q in (ends, ends[::-1]))


def curve_with_midpoint(point: str, sketch: dict) -> Optional[str]:
    """The one line or arc whose middle is at the point, or None when there is none or more than one."""
    place = entity_point(point, sketch)
    if place is None:
        return None
    found = []
    for curve in sketch["curves"]:
        kind = {"line": "l", "arc": "a"}.get(norm_type(curve["type"]))
        if kind and math.dist(side_point(curve, kind), [10 * place[0], 10 * place[1]]) <= 10 * SAME_PLACE:
            found.append(curve["id"])
    return found[0] if len(found) == 1 else None


class Joins:
    """The curve ends that are one sketch point. A record without `joined` does not say which ends are, so there the ends of
    lines, arcs and splines at one place count as one point."""

    def __init__(self, sketch: dict, enabled: bool = True):
        self._group: Dict[str, int] = {}
        self._drawn: Dict[int, str] = {}
        if enabled:
            groups = sketch.get("joined")
            for n, group in enumerate(groups if groups is not None else _meeting_ends(sketch)):
                self._group.update((end, n) for end in group)

    def drawn(self, end: str) -> Optional[str]:
        """The SolidCraft point that already stands for this curve end (`c1.start`), or None."""
        return self._drawn.get(self._group.get(end, -1))

    def add(self, end: str, sc_point: str) -> None:
        """The build drew this curve end as `sc_point`. The first one drawn stands for all the ends that are one point."""
        if end in self._group:
            self._drawn.setdefault(self._group[end], sc_point)


def _meeting_ends(sketch: dict) -> List[Set[str]]:
    cells: Dict[tuple, Set[str]] = {}
    for curve in sketch["curves"]:
        ends = curve_ends(curve)
        if ends:
            for end, tail in zip(ends, ("start", "end")):
                cells.setdefault(tuple(round(x / SAME_PLACE) for x in end[:2]), set()).add(f"{curve['id']}.{tail}")
    return [cell for cell in cells.values() if len(cell) > 1]
