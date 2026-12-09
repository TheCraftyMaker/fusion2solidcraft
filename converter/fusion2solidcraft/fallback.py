"""The fallback: Fusion's bodies after a feature take the place of a feature that did not convert."""

from __future__ import annotations

from typing import List, Optional

from .report import Loss


class FallbackError(Exception):
    """The fallback itself failed, so the design can no longer follow Fusion."""


def _picked_token(ctx, pick: dict) -> Optional[str]:
    """The map token of a picked body: its own token, else the body with its component and name (a derived body)."""
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return token
    return ctx.bodies.find(pick.get("component"), pick["name"]) if pick.get("name") else None


def _consumed_tokens(ctx, result_bodies: List[dict]) -> List[str]:
    """Tokens of the bodies that the feature changed or used up in Fusion: its result bodies, its picked bodies and the
    owners of its picked faces and edges. Tool bodies stay when Fusion keeps them (isKeepToolBodies)."""
    keep_tools = bool(ctx.feature.get("properties", {}).get("isKeepToolBodies"))
    tokens = [b["token"] for b in result_bodies]
    for pick in ctx.feature.get("picks", []):
        if pick.get("kind") != "body":
            tokens.append(pick.get("body_token"))
        elif not (keep_tools and pick.get("role") == "tool"):
            tokens.append(_picked_token(ctx, pick))
    return [t for i, t in enumerate(tokens) if t and t not in tokens[:i]]


def apply_fallback(ctx, checkpoint: str, loss: Loss) -> None:
    """Restore the checkpoint from before the feature, remove the bodies that the feature changed or consumed, import
    results/<index>.step with the Fusion names and bind the Fusion tokens to them. Records the loss in ctx.losses."""
    ctx.session.restore(checkpoint)
    ctx.bodies.restore(checkpoint)
    ctx.losses.append(loss)
    result_bodies = ctx.result_bodies()

    remove = []
    for token in _consumed_tokens(ctx, result_bodies):
        if ctx.bodies.has(token):
            remove.append(ctx.bodies.sc_name(token))
            ctx.bodies.drop(token)
    present = set(ctx.session.body_names())
    remove = [n for n in remove if n in present]
    if remove:
        ctx.session.remove_bodies(remove)

    if not result_bodies:
        return
    data = ctx.bundle.result_step(ctx.index)
    if data is None:
        raise FallbackError(f"the bundle has no results/{ctx.index}.step to import Fusion's bodies from")
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in result_bodies]
    try:
        ctx.session.import_step(data, names)
    except ValueError as err:
        raise FallbackError(f"Fusion's bodies could not be imported: {err}") from err
