"""The fallback: Fusion's bodies after a feature take the place of a feature that did not convert."""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import List, Optional, Set, Tuple

from .context import NotMapped, sc_component, type_key
from .mcp_client import McpServerExited, McpTimeout
from .report import DERIVE_BASE_BODY, Loss
from .session import ImportRefused

log = logging.getLogger(__name__)


class FallbackError(Exception):
    """The fallback itself failed, so the design can no longer follow Fusion."""


def _picked_token(ctx, pick: dict) -> Optional[str]:
    """The map token of a picked body: its own token, else the body with its component and name (a derived body)."""
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return token
    return ctx.bodies.find(pick.get("component"), pick["name"]) if pick.get("name") else None


DERIVE_CHECKPOINT = "derive-fallback"

# The pick role of the bodies that a feature type uses up, as the add-in's PICK_FIELDS names it.
USED_UP_ROLES = {"Remove": "item", "Combine": "tools"}


def _uses_up(ctx, pick: dict) -> bool:
    """True for a picked body that the feature uses up in Fusion: the item of a Remove, and the tool bodies of a
    Combine unless Fusion keeps them (is_keep_tool_bodies)."""
    kind = type_key(ctx.feature.get("type", ""))
    if pick.get("role") != USED_UP_ROLES.get(kind):
        return False
    return not (kind == "Combine" and ctx.feature.get("properties", {}).get("is_keep_tool_bodies"))


def _gone_after(ctx, pick: dict, mapped: Optional[str]) -> bool:
    """True for a picked body that Fusion no longer has after this feature, such as a join participant that Fusion
    merged into the result body. A pick without a token (a derived body) uses the token that the map found by
    component and name: the map holds Fusion tokens, so the bundle can judge it too."""
    token = pick.get("token") or mapped
    return bool(token) and ctx.bundle is not None and ctx.bundle.body_gone_after(token, ctx.index)


def _consumed_tokens(ctx, result_bodies: List[dict]) -> Tuple[List[str], Set[str]]:
    """Tokens of the bodies that the feature changed or used up in Fusion: its result bodies, and the picked bodies
    that it uses up or that Fusion no longer has after it. Any other picked body stays as it is. The set holds the
    tokens that only the second rule (Fusion no longer has the body) adds."""
    tokens = [b["token"] for b in result_bodies]
    gone: Set[str] = set()
    for pick in ctx.feature.get("picks", []):
        if pick.get("kind") != "body":
            continue
        token = _picked_token(ctx, pick)
        if _uses_up(ctx, pick):
            tokens.append(token)
        elif _gone_after(ctx, pick, token):
            tokens.append(token)
            gone.add(token)
    tokens = [t for i, t in enumerate(tokens) if t and t not in tokens[:i]]
    return tokens, gone - {b["token"] for b in result_bodies}


def apply_fallback(ctx, checkpoint: str, loss: Loss) -> None:
    """Restore the checkpoint from before the feature, remove the bodies that the feature changed or consumed, import
    results/<index>.step with the Fusion names and bind the Fusion tokens to them. Records the loss in ctx.losses,
    with the bodies removed only because Fusion no longer has them."""
    ctx.session.restore(checkpoint)
    ctx.bodies.restore(checkpoint)
    result_bodies = ctx.result_bodies()
    found = _remove_consumed(ctx, result_bodies, loss)
    if result_bodies:
        _import_results(ctx, result_bodies, found)
    elif _is_derive(ctx):
        reason = _derive_fallback(ctx)
        if reason:
            _note_fallback(ctx, f"the fallback imported nothing: {reason}")


def _is_derive(ctx) -> bool:
    return type_key(ctx.feature.get("type", "")) == "Derive"


def _note_fallback(ctx, reason: str) -> None:
    """Add `reason` to the fallback loss, which is the last loss, and to the warnings."""
    ctx.losses[-1] = replace(ctx.losses[-1], message=f"{ctx.losses[-1].message}; {reason}")
    ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature.get('name')}): {reason}")


def _remove_consumed(ctx, result_bodies: List[dict], loss: Loss) -> List[Tuple[str, str]]:
    """Remove the bodies that the feature changed or used up, and record the loss. Returns the token and SolidCraft
    name of each removed body."""
    consumed, gone = _consumed_tokens(ctx, result_bodies)
    found = [(t, ctx.bodies.sc_name(t)) for t in consumed if ctx.bodies.has(t)]
    for token, _ in found:
        ctx.bodies.drop(token)
    present = set(ctx.session.body_names())
    found = [(t, n) for t, n in found if n in present]
    noted = [f"{n} (token {t})" for t, n in found if t in gone]
    if noted:
        loss = replace(loss, message=f"{loss.message}; removed because Fusion no longer has them after this item: "
                                     + ", ".join(noted))
    if _is_derive(ctx):
        # The mapper may have recorded the base-body loss before its move failed. The fallback imports again, so it
        # records the loss again when that works.
        ctx.losses[:] = [l for l in ctx.losses if l.code != DERIVE_BASE_BODY]
    ctx.losses.append(loss)
    if found:
        ctx.session.remove_bodies([n for _, n in found])
    return found


def _import_results(ctx, result_bodies: List[dict], found: List[Tuple[str, str]]) -> None:
    """Import results/<index>.step with the Fusion names and bind the Fusion tokens to the imported bodies."""
    data = ctx.bundle.result_step(ctx.index)
    if data is None:
        raise FallbackError(f"the bundle has no results/{ctx.index}.step to import Fusion's bodies from")
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in result_bodies]
    try:
        # results/<index>.step holds the bodies in the frame of their component, so they go into that component.
        final = ctx.session.import_step(data, names, sc_component(ctx.session, result_bodies[0].get("component")),
                                        feature_name=ctx.feature.get("name"))
    except ImportRefused as err:
        # The import changed nothing, but the bodies that this feature changed or used up are already removed, so the run
        # goes on without them and without Fusion's bodies of this item.
        for b in result_bodies:
            ctx.bodies.drop(b["token"])
        reason = f"the fallback imported nothing: SolidCraft refused the import: {err}"
        if found:
            reason += "; the bodies that the feature changed or used up were removed: " + ", ".join(
                f"{n} (token {t})" for t, n in found)
        _note_fallback(ctx, reason)
        return
    except ValueError as err:
        raise FallbackError(f"Fusion's bodies could not be imported: {err}") from err
    for b, wanted, name in zip(result_bodies, names, final):
        if name != wanted:
            ctx.bodies.assign(b["token"], name, b["name"], b.get("component"))
            ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature.get('name')}): the imported body "
                                f"{b['name']!r} is named {name!r} in SolidCraft, because SolidCraft refused the "
                                f"name {wanted!r}")


def _derive_fallback(ctx) -> Optional[str]:
    """A Derive has no results/<index>.step. Its source's final geometry goes in at the Fusion transform. When the
    source cannot give the recorded bodies, or the move fails, nothing stays imported. Returns that reason, or None."""
    from .mappers.derive import import_derived

    ctx.session.checkpoint(DERIVE_CHECKPOINT)
    ctx.bodies.checkpoint(DERIVE_CHECKPOINT)
    try:
        steps = import_derived(ctx)
        if steps:
            ctx.session.batch(steps)
    except NotMapped as err:
        ctx.session.forget(DERIVE_CHECKPOINT)
        return err.reason
    except (McpServerExited, McpTimeout):
        raise
    except Exception as err:  # pylint: disable=broad-exception-caught
        # The derived bodies stay out and the reason goes into the loss, so the conversion goes on. The traceback goes
        # to the log.
        log.exception("timeline item %d: the derived bodies could not be moved to the Fusion transform", ctx.index)
        ctx.session.restore(DERIVE_CHECKPOINT)
        ctx.bodies.restore(DERIVE_CHECKPOINT)
        ctx.losses[:] = [l for l in ctx.losses if l.code != DERIVE_BASE_BODY]
        return f"the derived bodies could not be moved to the Fusion transform: {err}"
    ctx.session.forget(DERIVE_CHECKPOINT)
    return None
