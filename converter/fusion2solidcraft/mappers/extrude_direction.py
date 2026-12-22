"""Where an extrude starts and which way it runs, from the sketch normals and the points of the record."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped
from ..sketch_text import built_turned
from .extrude_profiles import SUGGESTION, profile_picks


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _profile_point(ctx: FeatureContext) -> List[float]:
    pick = profile_picks(ctx.feature)[0]
    return pick.get("point_cm") or pick["point"]


def sketch_normal(ctx: FeatureContext, pick: dict) -> List[float]:
    """The normal of the sketch of a profile pick, as SolidCraft builds that sketch."""
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    sign = -1.0 if built_turned(sketch) else 1.0
    return [sign * sketch["transform"][i] for i in (2, 6, 10)]


def profile_normal(ctx: FeatureContext) -> List[float]:
    pick = profile_picks(ctx.feature)[0]
    if "sketch_index" not in pick:
        raise NotMapped("the direction of the extrude from a body face profile is not known", SUGGESTION)
    return sketch_normal(ctx, pick)


def _moved(point: List[float], normal: List[float], distance: float) -> List[float]:
    return [p + n * distance for p, n in zip(point, normal)]


def vector(point: List[float], other: List[float]) -> List[float]:
    """The vector from `point` to `other`."""
    return [o - p for o, p in zip(other, point)]


def start_point(ctx: FeatureContext) -> List[float]:
    """The point of the first profile, moved along the sketch normal to where the extrude starts."""
    point = _profile_point(ctx)
    start = ctx.feature["properties"].get("start_extent") or {}
    offset = (start.get("offset") or {}).get("value") or 0.0
    if start.get("type") == "OffsetStartDefinition":
        return _moved(point, profile_normal(ctx), offset)
    target = start.get("entity_point_cm")
    if start.get("type") != "FromEntityStartDefinition" or not target:
        return point
    normal = profile_normal(ctx)
    point = _moved(point, normal, dot(normal, vector(point, target)))
    return _moved(point, start.get("entity_normal") or [0.0, 0.0, 0.0], offset)
