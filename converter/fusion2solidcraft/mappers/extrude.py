"""Extrude to solid.extrude, or to surface.extrude for a surface extrude.

The record is the add-in's Extrude record, pinned by `extrude_properties` in schema/features/extrude.schema.json. The picks
with the role `profile` are the profiles (sketch regions, planar body faces, sketch texts or sketch curves). The body picks
with the role `participant` are the targets of a join, cut or intersect; with none, every body the extrude touches takes
part, as in Fusion (all_bodies_touched). The picks with the role `to`, `to2` and `from` are the targets of the extents and
of the start. A property that is null, because Fusion did not give it, makes the feature fall back. Distances come from the
model parameters with the roles `AlongDistance` and `AgainstDistance` when the bundle has them. A record with read_errors or
unreadable_picks makes the feature fall back, as for the body operations, because a failed read of the participants must not
become all_bodies_touched.

SolidCraft takes one sketch, or one kind of profile, in each call. A join or cut with several gives one call for each, and a
new body gives one for each when every result body lies over the profiles of one call. An intersect cannot be split.
"""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..orientation import oriented
from .extrude_bodies import group_bodies, step_bodies
from .extrude_direction import along_recorded, dot, plane_normal
from .extrude_extents import extents, required, start_fields, taper_fields
from .extrude_profiles import Group, profile_groups
from .extrude_split import split_join
from .extrude_walls import check_profile_kind, surface_fields, thin_fields

SUGGESTION = "solid.extrude"

OPERATIONS = {"NewBody": "new", "Join": "join", "Cut": "cut", "Intersect": "intersect", "NewComponent": "new"}
SWAPPED = {"inside": "outside", "outside": "inside"}


def _operation(ctx: FeatureContext, props: dict) -> str:
    """The SolidCraft operation of the extrude. A new component is a new body in the component that the Occurrence item of
    the timeline already made."""
    operation = required(props, "operation", "operation")
    ensure_named("operation", operation, SUGGESTION)
    op = OPERATIONS.get(operation)
    if op is None:
        raise NotMapped(f"the operation {operation} has no mapping", SUGGESTION)
    if operation == "NewComponent":
        components = {b.get("component") for b in ctx.result_bodies()}
        missing = sorted(c for c in components if c not in ctx.session.component_names())
        if missing or not components:
            raise NotMapped(f"the operation NewComponent needs a component that SolidCraft lacks: {missing}",
                            "solid.extrude with operation new_component")
    return op


def _check_groups(ctx: FeatureContext, groups: List[Group], common: Dict[str, object]) -> None:
    """Refuse what several calls cannot do as one extrude: opposite directions, and a wall side that each call would have
    to find on its own although Fusion's result holds all of them."""
    if len(groups) < 2:
        return
    if common.get("side") in SWAPPED and any(g.kind == "curves" for g in groups):
        raise NotMapped("a thin extrude of open curves with a wall on one side, in several sketches, has no mapping",
                        SUGGESTION)
    normals = [plane_normal(ctx, g.picks[0]) for g in groups]
    if common.get("direction") != "symmetric" and any(dot(normals[0], n) < 0 for n in normals[1:]):
        raise NotMapped("the sketches of the extrude face opposite ways, and one extent cannot serve both",
                        "one solid.extrude per sketch")


def _steps(ctx: FeatureContext, common: Dict[str, object], groups: List[Group], bodies: List[dict],
           command: str) -> List[dict]:
    name = ctx.feature["name"]
    steps = []
    for n, (group, names) in enumerate(zip(groups, bodies), start=1):
        params = {"name": name if n == 1 else f"{name} ({n})", **group.params, **along_recorded(ctx, group.picks[0], common), **names}
        step = {"command": command, "params": params}
        if group.kind == "curves" and params.get("side") in SWAPPED:
            # SolidCraft and Fusion can take the two sides of an open curve the other way round.
            step = oriented(ctx, step, dict(params, side=SWAPPED[params["side"]]), _changed_body(ctx, params))
        steps.append(step)
    return steps


def _changed_body(ctx: FeatureContext, params: dict) -> str:
    """The body that an extrude step makes or changes, whose shape tells the two wall sides apart."""
    names = params.get("body_names") or [params.get("body_name")]
    body = names[0] or next(iter(params.get("targets") or []), None)
    if body:
        return body
    known = [b for b in ctx.result_bodies() if ctx.bodies.has(b["token"])]
    if not known:
        raise NotMapped("the bundle has no Fusion result to decide the side of the thin wall", SUGGESTION)
    return ctx.bodies.sc_name(known[0]["token"])


def map_extrude(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "extrude")
    op = _operation(ctx, props)
    extent_type = required(props, "extent_type", "extent type")
    ensure_named("extent_type", extent_type, SUGGESTION)
    one = required(props, "extent_one", "first extent")
    start = required(props, "start_extent", "start")
    thin = required(props, "is_thin_extrude", "thin flag")
    solid = required(props, "is_solid", "solid flag")

    groups = profile_groups(ctx, curves_allowed=thin or not solid)
    for group in groups:
        check_profile_kind(group, thin, solid)
    common: Dict[str, object] = dict(extents(ctx, props, extent_type, one))
    common.update(taper_fields(ctx, props, extent_type))
    common.update(start_fields(ctx, start))
    if thin:
        common.update(thin_fields(ctx, props, extent_type))
    if not solid:
        surface_fields(common, op, props["operation"])
    else:
        common["operation"] = op
    _check_groups(ctx, groups, common)
    bodies = group_bodies(ctx, op, groups)
    if not solid:
        bodies = [{k: v for k, v in b.items() if k.startswith("body")} for b in bodies]
    steps = _steps(ctx, common, groups, bodies, "solid.extrude" if solid else "surface.extrude")
    if len(steps) == 1 and solid and not thin:
        return split_join(ctx, steps[0]["params"], lambda: step_bodies(ctx, "new"))
    return steps


def register(mappers: dict) -> None:
    mappers["Extrude"] = map_extrude
