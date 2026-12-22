"""The body fields of a solid feature that makes a body or joins, cuts or intersects bodies."""

from __future__ import annotations

from typing import Dict

from ..context import FeatureContext
from ..picks import resolve_body


def operation_bodies(ctx: FeatureContext, op: str) -> Dict[str, object]:
    """The bodies that a join, cut or intersect changes (the picks with the role participant; with none, every body the
    feature touches, as in Fusion), or the names of the bodies that a new-body feature makes."""
    targets = [resolve_body(ctx, p) for p in ctx.feature.get("picks", []) if p.get("role") == "participant"]
    if op != "new":
        return {"targets": targets} if targets else {"all_bodies_touched": True}
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in ctx.result_bodies()
             if not ctx.bodies.has(b["token"])]
    if len(names) == 1:
        return {"body_name": names[0]}
    return {"body_names": names} if names else {}
