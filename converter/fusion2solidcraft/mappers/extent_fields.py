"""The fields of an extent that several features share: a recorded angle, and the target of a to-object extent."""

from __future__ import annotations

from ..context import FeatureContext, NotMapped
from ..picks import resolve_face
from ..units import is_formula, point_mm, rad_to_deg


def angle_field(ctx: FeatureContext, angle: dict) -> str:
    """An angle field: the recorded expression with its parameters renamed, or the recorded value in degrees for an
    expression of numbers only, which Fusion reads in the unit of the design."""
    text = (angle.get("expression") or "").strip()
    if text and not is_formula(text):
        return ctx.params.convert(text)
    return f"{rad_to_deg(angle['value'])} deg"


def to_target(ctx: FeatureContext, feature: str, suggestion: str) -> object:
    """The `to` of a to-object extent, from the one pick with the role `to`."""
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == "to"]
    if len(picks) != 1:
        raise NotMapped(f"the to-object extent records {len(picks)} targets, one is needed", suggestion)
    pick = picks[0]
    kind = pick["kind"]
    if kind == "plane":
        return {"plane": pick["name"]}
    if kind == "construct_point":
        return {"construct_point": pick["name"]}
    if kind == "face":
        return resolve_face(ctx, pick)
    if kind in ("vertex", "point"):
        return point_mm(pick["point_cm"])
    raise NotMapped(f"a {kind} pick has no mapping as the target of a {feature}", suggestion)
