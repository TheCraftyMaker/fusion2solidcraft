"""What the pick resolvers share: the Unresolved error, a size comparison, and a pick's owner body and world point."""

from __future__ import annotations

from typing import List

from .units import point_mm

SIZE_REL = 1e-3


class Unresolved(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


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
