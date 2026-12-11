"""Shape deviation between two bodies, from SolidCraft's `inspect.compare`.

`inspect.compare` samples both surfaces and reports the largest distance from either surface to the other. It runs no
boolean, so it also gives an answer for bodies whose boolean fails. Two bodies have the same shape when that distance is
within TOLERANCE_MM. Face and edge counts do not decide: they only describe how a CAD system split the same surface.
"""

from __future__ import annotations

import math
from typing import NamedTuple

from .mcp_client import McpError, McpServerExited, McpTimeout

TOLERANCE_MM = 0.01


class Undecided(Exception):
    """SolidCraft could not compute a deviation."""


class Deviation(NamedTuple):
    max_mm: float
    identical: bool


def deviation(session, a: str, b: str) -> Deviation:
    """The largest surface deviation in mm between the bodies `a` and `b`, in both directions.
    Raises Undecided when SolidCraft refuses the compare or its reply has no number."""
    try:
        reply = session.compare(a, b, TOLERANCE_MM)
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        raise Undecided(str(err)) from err
    measured = reply.get("deviation") if isinstance(reply, dict) else None
    largest = measured.get("max_mm") if isinstance(measured, dict) else None
    if isinstance(largest, bool) or not isinstance(largest, (int, float)):
        raise Undecided("the reply of inspect.compare has no max_mm")
    if not (math.isfinite(largest) and largest >= 0):
        raise Undecided(f"the reply of inspect.compare has max_mm {largest}, which is not a distance")
    return Deviation(float(largest), bool(reply.get("identical")))
