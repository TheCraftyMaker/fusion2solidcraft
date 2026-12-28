"""Shape deviation between two bodies, from SolidCraft's `inspect.compare`.

`inspect.compare` samples both surfaces and reports the largest distance from either surface to the other. It runs no
boolean, so it also gives an answer for bodies whose boolean fails. Two bodies have the same shape when that distance is
within TOLERANCE_MM. Face and edge counts do not decide: they only describe how a CAD system split the same surface.
"""

from __future__ import annotations

import math
from typing import NamedTuple, Optional, Tuple

from .mcp_client import McpError, McpServerExited, McpTimeout

TOLERANCE_MM = 0.01
# SolidCraft makes the mesh finer when the tolerance is smaller. The limit stays TOLERANCE_MM.
FINER_MM = (0.008, 0.005, 0.002)
# How far the area of a good mesh may be from the exact area, as a share of the exact area.
MESH_AREA_SHARE = 0.001


class Undecided(Exception):
    """SolidCraft could not compute a deviation."""


class Deviation(NamedTuple):
    max_mm: float
    identical: bool


def deviation(session, a: str, b: str) -> Deviation:
    """The largest surface deviation in mm between the bodies `a` and `b`, in both directions.

    SolidCraft samples a mesh of each body, and it can mesh a face wrongly at one tolerance and correctly at another. A wrong
    mesh shows in its area. So a deviation over the limit from a mesh with a wrong area is measured again on finer meshes,
    and the first mesh with the right area decides. Without such a mesh the first deviation stays.
    Raises Undecided when SolidCraft refuses the first compare or its reply has no number."""
    found, mesh_ok = _measure(session, a, b, TOLERANCE_MM)
    if found.max_mm <= TOLERANCE_MM or mesh_ok is not False:
        return found
    for finer in FINER_MM:
        try:
            again, mesh_ok = _measure(session, a, b, finer)
        except Undecided:
            continue
        if mesh_ok:
            return again._replace(identical=again.max_mm <= TOLERANCE_MM)
    return found


def _measure(session, a: str, b: str, tolerance_mm: float) -> Tuple[Deviation, Optional[bool]]:
    """One compare: the deviation, and whether the meshes have the area of the bodies (None when the reply does not say)."""
    try:
        reply = session.compare(a, b, tolerance_mm)
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        raise Undecided(str(err)) from err
    largest = _number(reply, "deviation", "max_mm")
    if largest is None:
        raise Undecided("the reply of inspect.compare has no max_mm")
    if not (math.isfinite(largest) and largest >= 0):
        raise Undecided(f"the reply of inspect.compare has max_mm {largest}, which is not a distance")
    return Deviation(float(largest), bool(reply.get("identical"))), _mesh_ok(reply)


def _mesh_ok(reply: dict) -> Optional[bool]:
    areas = [(_number(reply, body, "area_mm2"), _number(reply, "deviation", way, "area_mm2"))
             for body, way in (("a", "a_to_b"), ("b", "b_to_a"))]
    if any(exact is None or sampled is None for exact, sampled in areas):
        return None
    return all(abs(sampled - exact) <= MESH_AREA_SHARE * exact for exact, sampled in areas)


def _number(reply, *path: str) -> Optional[float]:
    """The number at `path` in the reply, or None when there is none."""
    for key in path:
        reply = reply.get(key) if isinstance(reply, dict) else None
    return reply if isinstance(reply, (int, float)) and not isinstance(reply, bool) else None
