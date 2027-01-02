"""Where an extrude starts and which way it runs, from the sketch normals and the points of the record."""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped
from ..sketch_text import built_turned
from ..sketch_text_box import faces_back, is_text
from .extrude_profiles import SUGGESTION, profile_picks


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _profile_point(ctx: FeatureContext) -> List[float]:
    pick = profile_picks(ctx.feature)[0]
    return pick.get("point_cm") or pick["point"]


def plane_normal(ctx: FeatureContext, pick: dict) -> List[float]:
    """The normal of the sketch of a profile pick, as Fusion recorded it."""
    return [ctx.bundle.sketch(pick["sketch_index"])["transform"][i] for i in (2, 6, 10)]


def sketch_normal(ctx: FeatureContext, pick: dict) -> List[float]:
    """The normal of the sketch of a profile pick, as SolidCraft builds that sketch."""
    normal = plane_normal(ctx, pick)
    return [-n for n in normal] if built_turned(ctx.bundle.sketch(pick["sketch_index"])) else normal


def recorded_normal(ctx: FeatureContext, pick: dict) -> List[float]:
    """The normal along which Fusion extrudes a profile pick: the sketch normal, or its opposite for a text that faces the
    back of the sketch."""
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    text = next((c for c in sketch["curves"] if c["id"] == pick.get("curve_id") and is_text(c)), None)
    normal = plane_normal(ctx, pick)
    return [-n for n in normal] if text is not None and faces_back(sketch, text) else normal


def along_recorded(ctx: FeatureContext, pick: dict, params: Dict[str, object]) -> Dict[str, object]:
    """The fields of an extrude of the pick in the direction of the Fusion extrude, which its first profile sets. SolidCraft
    extrudes along the normal of the sketch as it is built. A target sets its own direction."""
    if "sketch_index" not in pick or dot(sketch_normal(ctx, pick), recorded_normal(ctx, profile_picks(ctx.feature)[0])) > 0:
        return params
    out = dict(params)
    if "start_offset" in out and "from" not in out:
        out["start_offset"] = f"-({out['start_offset']})"
    if "to" in out or out.get("direction") == "symmetric":
        return out
    if out.pop("direction", None) != "negative":
        out["direction"] = "negative"
    return out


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
        return _moved(point, recorded_normal(ctx, profile_picks(ctx.feature)[0]), offset)
    target = start.get("entity_point_cm")
    if start.get("type") != "FromEntityStartDefinition" or not target:
        return point
    normal = profile_normal(ctx)
    point = _moved(point, normal, dot(normal, vector(point, target)))
    return _moved(point, start.get("entity_normal") or [0.0, 0.0, 0.0], offset)
