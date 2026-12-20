"""Body operations: Remove, Combine, Move and Copy/Paste Body. Split Body is in split_body.py.

The records are the add-in's records, pinned by combine_properties, move_properties, remove_properties and
copy_paste_body_properties in schema/features/copy_paste_body.schema.json. Bodies are found by their native token (picks.resolve_body).
A record that the add-in could not read, or that has a picked entity with no record kind (`unreadable_picks`), makes
the feature fall back: the selection is not complete.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..picks import resolve_body
from ..units import cm_to_mm

COMBINE_OPERATIONS = {"Join": "join", "Cut": "cut", "Intersect": "intersect"}


def _props(ctx: FeatureContext) -> dict:
    return ctx.feature.get("properties", {})


def _token(ctx: FeatureContext, pick: dict) -> Optional[str]:
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return token
    return ctx.bodies.find(pick.get("component"), pick["name"]) if pick.get("name") else None


def map_remove(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "remove")
    picks = ctx.body_picks("item")
    if not picks:
        raise NotMapped("the remove records no body", "solid.remove")
    names = [resolve_body(ctx, p) for p in picks]
    for pick in picks:
        token = _token(ctx, pick)
        if token:
            ctx.bodies.drop(token)
    return [{"command": "solid.remove", "params": {"name": ctx.feature["name"], "bodies": names}}]


def map_combine(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "combine")
    props = _props(ctx)
    ensure_named("operation", props.get("operation"), "solid.combine")
    operation = COMBINE_OPERATIONS.get(props.get("operation"))
    if operation is None:
        raise NotMapped(f"the combine operation {props.get('operation')} has no mapping", "solid.combine")
    if props.get("is_keep_tool_bodies") is None:
        raise NotMapped("Fusion did not give whether the combine keeps its tool bodies", "solid.combine")
    if props.get("is_new_component") is None or props["is_new_component"]:
        raise NotMapped("a combine into a new component has no mapping yet", "solid.combine with new_component")
    targets, tools = ctx.body_picks("target"), ctx.body_picks("tools")
    if len(targets) != 1 or not tools:
        raise NotMapped(f"the combine records {len(targets)} target bodies and {len(tools)} tool bodies, "
                        "not one target and at least one tool", "solid.combine")
    params: Dict[str, object] = {"name": ctx.feature["name"], "target": resolve_body(ctx, targets[0]),
                                 "tools": [resolve_body(ctx, p) for p in tools], "operation": operation}
    if props["is_keep_tool_bodies"]:
        params["keep_tools"] = True
    return [{"command": "solid.combine", "params": params}]


def map_move(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "move")
    m = _props(ctx).get("transform")
    if m is None:
        raise NotMapped("Fusion did not give the transform of the move", "solid.move")
    picks = ctx.feature.get("picks", [])
    if not picks or any(p.get("kind") != "body" for p in picks):
        raise NotMapped("the move picks something other than bodies", "solid.move on faces or sketches")
    params: Dict[str, object] = {"name": ctx.feature["name"], "bodies": [resolve_body(ctx, p) for p in picks]}
    shift = [cm_to_mm(m[3]), cm_to_mm(m[7]), cm_to_mm(m[11])]
    rotation = m[0:3] + m[4:7] + m[8:11]
    if all(abs(a - b) < 1e-12 for a, b in zip(rotation, [1, 0, 0, 0, 1, 0, 0, 0, 1])):
        params["translate"] = shift
    else:
        params["matrix"] = (m[0:3] + [shift[0]] + m[4:7] + [shift[1]] + m[8:11] + [shift[2]] + [0, 0, 0, 1])
    return [{"command": "solid.move", "params": params}]


def map_copy_paste_body(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "copy and paste")
    picks = ctx.body_picks("source")
    if not picks:
        raise NotMapped("the copy and paste records no source body", "solid.move with copy")
    created = ctx.result_bodies()
    if len(created) != len(picks):
        raise NotMapped(f"the copy and paste has {len(picks)} source bodies and {len(created)} result bodies",
                        "solid.move with copy")
    sources = [resolve_body(ctx, p) for p in picks]
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in created]
    return [{"command": "solid.move",
             "params": {"name": ctx.feature["name"], "bodies": sources, "copy": True, "body_names": names}}]


def register(mappers: dict) -> None:
    mappers["Remove"] = map_remove
    mappers["Combine"] = map_combine
    mappers["Move"] = map_move
    mappers["CopyPasteBody"] = map_copy_paste_body
