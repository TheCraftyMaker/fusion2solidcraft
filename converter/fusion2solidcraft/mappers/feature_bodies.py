"""The bodies that a solid feature changes or makes, as the targets, all_bodies_touched and body name fields."""

from __future__ import annotations

from typing import Dict

from ..context import FeatureContext
from ..picks import resolve_body


def feature_bodies(ctx: FeatureContext, op: str) -> Dict[str, object]:
    """The bodies that a join, cut or intersect changes, or the names of the bodies that a new-body feature makes. The
    targets are the picks with the role `participant`."""
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == "participant"]
    targets = [resolve_body(ctx, p) for p in picks]
    if op != "new":
        return {"targets": targets} if targets else {"all_bodies_touched": True}
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in ctx.result_bodies()
             if not ctx.bodies.has(b["token"])]
    if len(names) == 1:
        return {"body_name": names[0]}
    return {"body_names": names} if names else {}
