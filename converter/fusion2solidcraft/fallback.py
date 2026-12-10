"""The fallback: Fusion's bodies after a feature take the place of a feature that did not convert."""

from __future__ import annotations

from typing import List, Optional

from .context import NotMapped, sc_component, type_key
from .report import Loss


class FallbackError(Exception):
    """The fallback itself failed, so the design can no longer follow Fusion."""


def _picked_token(ctx, pick: dict) -> Optional[str]:
    """The map token of a picked body: its own token, else the body with its component and name (a derived body)."""
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return token
    return ctx.bodies.find(pick.get("component"), pick["name"]) if pick.get("name") else None


# The pick role of the bodies that a feature type uses up, as the add-in's PICK_FIELDS names it.
USED_UP_ROLES = {"Remove": "item", "Combine": "tools"}


def _uses_up(ctx, pick: dict) -> bool:
    """True for a picked body that the feature uses up in Fusion: the item of a Remove, and the tool bodies of a
    Combine unless Fusion keeps them (is_keep_tool_bodies)."""
    kind = type_key(ctx.feature.get("type", ""))
    if pick.get("role") != USED_UP_ROLES.get(kind):
        return False
    return not (kind == "Combine" and ctx.feature.get("properties", {}).get("is_keep_tool_bodies"))


def _gone_after(ctx, pick: dict) -> bool:
    """True for a picked body that Fusion no longer has after this feature, such as a join participant that Fusion
    merged into the result body."""
    token = pick.get("token")
    return bool(token) and ctx.bundle is not None and ctx.bundle.body_gone_after(token, ctx.index)


def _consumed_tokens(ctx, result_bodies: List[dict]) -> List[str]:
    """Tokens of the bodies that the feature changed or used up in Fusion: its result bodies, and the picked bodies
    that it uses up or that Fusion no longer has after it. Any other picked body stays as it is."""
    tokens = [b["token"] for b in result_bodies]
    for pick in ctx.feature.get("picks", []):
        if pick.get("kind") == "body" and (_uses_up(ctx, pick) or _gone_after(ctx, pick)):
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
        if type_key(ctx.feature.get("type", "")) == "Derive":
            _derive_fallback(ctx)
        return
    data = ctx.bundle.result_step(ctx.index)
    if data is None:
        raise FallbackError(f"the bundle has no results/{ctx.index}.step to import Fusion's bodies from")
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in result_bodies]
    try:
        # results/<index>.step holds the bodies in the frame of their component, so they go into that component.
        ctx.session.import_step(data, names, sc_component(ctx.session, result_bodies[0].get("component")))
    except ValueError as err:
        raise FallbackError(f"Fusion's bodies could not be imported: {err}") from err


def _derive_fallback(ctx) -> None:
    """A Derive has no results/<index>.step. Its source's final geometry goes in at the Fusion transform. When the
    source cannot give the recorded bodies, the loss stays and nothing is imported."""
    from .mappers.derive import import_derived

    try:
        steps = import_derived(ctx)
    except NotMapped:
        return
    if steps:
        try:
            ctx.session.batch(steps)
        except Exception as err:
            raise FallbackError(f"the derived bodies could not be moved to the Fusion transform: {err}") from err
