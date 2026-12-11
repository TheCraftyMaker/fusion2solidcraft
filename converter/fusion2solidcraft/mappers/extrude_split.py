"""A Join extrude of several profiles: a profile that touches no target becomes a body of its own.

Fusion makes a separate body of each profile of a join that touches nothing. SolidCraft's join keeps such a piece inside the
target body, as one more shell, and its `touching` options do not change that. So the join takes the profiles that touch a
target, and each other profile is a new-body extrude.

A profile touches when joining it alone does not add a shell to the design. The probe joins each profile alone, counts the
shells of every body (`kernel.shells` of the measure) before and after, and goes back to the checkpoint. A profile that only
meets a touching profile is part of the same tool body, so the probe joins each remaining profile together with the touching
ones, until no more profile joins them. A join that bridges
two bodies removes a shell, and a profile that lies on a body adds none. When the shells cannot be read, or SolidCraft
refuses a probe, the extrude stays one join.
"""

from __future__ import annotations

import copy
from typing import Callable, List, Optional

from ..context import FeatureContext
from ..mcp_client import McpError, McpServerExited, McpTimeout
from ..session import StepFailed

PROBE = "join-probe"
_FATAL = (McpServerExited, McpTimeout)


def split_join(ctx: FeatureContext, params: dict, new_body: Callable[[], dict]) -> List[dict]:
    """The steps of an extrude whose mapped params are `params`. `new_body()` names the body of a new-body extrude.

    Gives the one step of `params` unless it is a join of several profiles of which some touch nothing."""
    whole = [{"command": "solid.extrude", "params": params}]
    profiles = params.get("profiles")
    if params.get("operation") != "join" or not isinstance(profiles, list) or len(profiles) < 2:
        return whole
    apart = _touching_nothing(ctx, params, profiles)
    if not apart or len(apart) == len(profiles):
        return whole
    joined = dict(params, profiles=[p for p in profiles if p not in apart])
    steps = [{"command": "solid.extrude", "params": joined}]
    for n, profile in enumerate(apart, start=2):
        piece = {k: v for k, v in params.items() if k not in ("targets", "all_bodies_touched")}
        piece.update(profiles=[profile], operation="new", name=f"{params['name']} ({n})")
        if len(apart) == 1:
            piece.update({k: v for k, v in new_body().items() if k == "body_name"})
        steps.append({"command": "solid.extrude", "params": piece})
    return steps


def _shells(session) -> Optional[int]:
    """The shells of all bodies of the design together, or None when SolidCraft does not give them."""
    total = 0
    for body in session.measure().get("bodies", []):
        shells = (body.get("kernel") or {}).get("shells")
        if not isinstance(shells, int):
            return None
        total += shells
    return total


def _touching_nothing(ctx: FeatureContext, params: dict, profiles: List[int]) -> List[int]:
    """The profiles that touch neither a target nor a profile that does, in order.

    A profile that lies on a target is touching. One that only meets a touching profile is part of the same tool body in
    Fusion, so it is touching too. The probe finds the first kind alone, then joins each other profile together with the
    touching ones until no more profiles join them."""
    try:
        before = _shells(ctx.session)
    except _FATAL:
        raise
    except McpError:
        return []
    touching = _lying_on_a_body(ctx, params, profiles, before)
    if not touching:
        return []
    while True:
        joined = _next_to_touching(ctx, params, profiles, touching)
        if joined is None:
            return []
        if not joined:
            return [p for p in profiles if p not in touching]
        touching.append(joined[0])


def _lying_on_a_body(ctx: FeatureContext, params: dict, profiles: List[int], before: Optional[int]) -> List[int]:
    """The profiles whose join alone adds no shell, or [] when a probe has no answer."""
    if before is None:
        return []
    touching = []
    for profile in profiles:
        after = _join(ctx, params, [profile])
        if after is None:
            return []
        if after <= before:
            touching.append(profile)
    return touching


def _next_to_touching(ctx: FeatureContext, params: dict, profiles: List[int], touching: List[int]) -> Optional[List[int]]:
    """[profile] for the first other profile that joins the touching ones without a new shell, [] when there is none, and
    None when a probe has no answer."""
    base = _join(ctx, params, _in_order(profiles, touching))
    for profile in [p for p in profiles if p not in touching]:
        after = _join(ctx, params, _in_order(profiles, touching + [profile]))
        if base is None or after is None:
            return None
        if after <= base:
            return [profile]
    return []


def _in_order(profiles: List[int], chosen: List[int]) -> List[int]:
    return [p for p in profiles if p in chosen]


def _join(ctx: FeatureContext, params: dict, profiles: List[int]) -> Optional[int]:
    """The shells of the design after a join of these profiles, which is then undone. None when SolidCraft refuses.

    A stopped or hung server is not asked to restore: a second wait gains nothing."""
    session = ctx.session
    step = {"command": "solid.extrude", "params": dict(copy.deepcopy(params), profiles=profiles)}
    try:
        session.checkpoint(PROBE)
    except _FATAL:
        raise
    except McpError:
        return None
    try:
        session.batch([step])
        shells = _shells(session)
    except _FATAL:
        raise
    except (StepFailed, McpError):
        shells = None
    session.restore(PROBE)
    return shells
