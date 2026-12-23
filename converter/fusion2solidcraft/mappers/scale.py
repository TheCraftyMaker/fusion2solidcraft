"""Scale: uniform or non-uniform, about a recorded point, to solid.scale."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped
from ..picks import resolve_bodies
from ..units import is_formula, point_mm
from .face_tools import complete, role_picks

SUGGESTION = "solid.scale"


def _factor(ctx: FeatureContext, record):
    """A factor: the parameter expression, else the recorded number."""
    if not record:
        raise NotMapped("Fusion gave no factor for the scale", SUGGESTION)
    expression = ctx.params.expr_for(ctx.index, record["role"]) if record.get("role") else None
    if expression:
        return expression
    text = (record.get("expression") or "").strip()
    if text and not is_formula(text):
        return ctx.params.convert(text)
    return record["value"]


def map_scale(ctx: FeatureContext) -> List[dict]:
    props = complete(ctx, "scale")
    if props.get("origin_cm") is None:
        raise NotMapped("Fusion gave no point for the scale", SUGGESTION)
    picks = role_picks(ctx, "bodies")
    if not picks or any(p.get("kind") != "body" for p in picks):
        raise NotMapped("the scale picks something other than bodies", SUGGESTION)
    params = {"name": ctx.feature["name"], "bodies": resolve_bodies(ctx, picks), "origin": point_mm(props["origin_cm"])}
    if props.get("is_uniform") is True:
        params["factor"] = _factor(ctx, props.get("factor"))
    elif props.get("is_uniform") is False:
        params["factors"] = [_factor(ctx, f) for f in props.get("factors") or [None]]
    else:
        raise NotMapped("Fusion did not give whether the scale is uniform", SUGGESTION)
    return [{"command": SUGGESTION, "params": params}]


def register(mappers: dict) -> None:
    mappers["Scale"] = map_scale
