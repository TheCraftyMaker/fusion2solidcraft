"""Rib to solid.rib and Web to solid.web.

Fusion's flag for the side on which the wall grows depends on more than the curve and the sketch plane. So both sides
are built, and the one with the shape of Fusion's result is kept.

A web that Fusion extends ends on the body at each side. SolidCraft's `support` end does the same, but it is square to the
curve and leaves a gap at a wall that is round or not square to it. There, the end runs into the wall by a distance."""

from __future__ import annotations

import math
from typing import Dict, Iterable, Iterator, List, Optional

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..mcp_client import McpError, McpServerExited, McpTimeout
from ..orientation import first_steps_of_fusions_shape
from ..units import cm_to_mm
from .curve_chains import chains, free_ends, reach
from .path_curves import curve_refs

RIB = "solid.rib"
WEB = "solid.web"
OVERLAP_MM = 0.1  # How far an end goes into the wall after the whole width of the web has reached it.


def _flag(props: dict, key: str, what: str, command: str) -> bool:
    if props.get(key) is None:
        raise NotMapped(f"Fusion did not give {key} of the {what}", command)
    return props[key]


def _size(ctx: FeatureContext, value: Optional[dict], what: str, command: str) -> str:
    if value is None:
        raise NotMapped(f"Fusion did not give the {what}", command)
    return ctx.length(value.get("role"), value)


def _target(ctx: FeatureContext, what: str, command: str) -> str:
    """The body that the feature joins. The record does not name it, so it comes from Fusion's result."""
    bodies = ctx.result_bodies()
    if len(bodies) != 1 or not ctx.bodies.has(bodies[0]["token"]):
        raise NotMapped(f"the result does not give the one body that the {what} joins", command)
    return ctx.bodies.sc_name(bodies[0]["token"])


def _common(ctx: FeatureContext, props: dict, what: str, command: str) -> Dict[str, object]:
    """The fields that do not depend on the curves."""
    if not _flag(props, "is_symmetric", what, command):
        raise NotMapped(f"the thickness of the {what} is on one side of its curves, and {command} puts half of it on each side",
                        command)
    if (props.get("draft_angle") or {}).get("value"):
        raise NotMapped(f"the draft angle of a {what} is not mapped, because no Fusion result proves it", command)
    extent = props.get("extent_type")
    ensure_named("extent type", extent, command)
    if extent not in ("ToNext", "Distance"):
        raise NotMapped(f"Fusion did not give the extent type of the {what}", command)
    params: Dict[str, object] = {"thickness": _size(ctx, props.get("thickness"), f"thickness of the {what}", command),
                                 "participants": [_target(ctx, what, command)]}
    if extent == "Distance":
        params["depth"] = _size(ctx, props.get("depth"), f"depth of the {what}", command)
    if (props.get("fillet_radius") or {}).get("value"):
        params["fillet"] = _size(ctx, props["fillet_radius"], f"fillet radius of the {what}", command)
    return params


def _picked_curves(ctx: FeatureContext, what: str, command: str) -> List[dict]:
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == "curve"]
    if not picks or any(p.get("kind") != "sketch_curve" for p in picks):
        raise NotMapped(f"the {what} records no sketch curves", command)
    if len({p["sketch_index"] for p in picks}) != 1:
        raise NotMapped(f"the curves of the {what} are in more than one sketch", command)
    return picks


def _both_sides(trials: Iterable[List[dict]]) -> Iterator[List[dict]]:
    """Each trial, and after it the same trial on the other side of the curves."""
    for trial in trials:
        yield trial
        yield [dict(s, params=dict(s["params"], flip=True)) for s in trial]


def _built(ctx: FeatureContext, trials: Iterable[List[dict]], body: str, what: str) -> List[dict]:
    return first_steps_of_fusions_shape(ctx, _both_sides(trials),
                                        f"no SolidCraft {what} has the shape of Fusion's result", lambda results: [body])


def map_rib(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "rib")
    params = _common(ctx, ctx.feature["properties"], "rib", RIB)
    refs = curve_refs(ctx, _picked_curves(ctx, "rib", RIB), "rib", RIB)
    step = {"command": RIB, "params": {"name": ctx.feature["name"], "sketch": refs[0][0],
                                       "curves": [curve for _, curve in refs], "extend": True, **params}}
    return _built(ctx, [[step]], params["participants"][0], "rib")


def _web_steps(ctx: FeatureContext, params: dict, walls: List[dict]) -> List[dict]:
    """One step for each of `walls`, which hold the `curves` and the end fields. solid.web makes a wall of each curve, so a
    chain of several curves is a solid.rib along the sketch normal."""
    name = ctx.feature["name"]
    return [{"command": RIB if wall.pop("chain") else WEB,
             "params": {"name": name if n == 0 else f"{name} ({n + 1})", "direction": "normal", **params, **wall}}
            for n, wall in enumerate(walls)]


def _run_into_walls(ctx: FeatureContext, chain: List[dict], sketch_index: int, body: str) -> Optional[dict]:
    """The end fields that take both ends of the chain into the body, or None when an end does not get there."""
    half_width = cm_to_mm(ctx.feature["properties"]["thickness"]["value"]) / 2
    box = ctx.result_bodies()[0]["bbox_cm"]
    size = cm_to_mm(math.dist(box[:3], box[3:]))
    try:
        distances = [reach(ctx, body, end, half_width, size) for end in free_ends(ctx, sketch_index, chain)]
    except (McpServerExited, McpTimeout):
        raise
    except McpError:
        return None
    if not distances or None in distances:
        return None
    start, end = (f"-{round(d + OVERLAP_MM, 4)} mm" for d in distances)
    return {"start_mode": "distance", "end_mode": "distance", "start_offset": start, "end_offset": end}


def _web_trials(ctx: FeatureContext, params: dict, groups: List[List[dict]], ids: Dict[str, object],
                sketch_index: int) -> Iterator[List[dict]]:
    """The steps with the ends that SolidCraft finds. For an extended web, then the steps with ends of a fixed length."""
    def wall(chain, fields):
        return {"chain": len(chain) > 1, "curves": [ids[c["id"]] for c in chain], **fields}

    extended = ctx.feature["properties"]["is_extended"]
    ends = {"start_mode": "support", "end_mode": "support"} if extended else {}
    if all(len(chain) == 1 for chain in groups):
        yield _web_steps(ctx, params, [{"chain": False, "curves": list(ids.values()), **ends}])
    else:
        yield _web_steps(ctx, params, [wall(chain, ends) for chain in groups])
    if extended:
        fields = [_run_into_walls(ctx, chain, sketch_index, params["participants"][0]) for chain in groups]
        if None not in fields:
            yield _web_steps(ctx, params, [wall(chain, f) for chain, f in zip(groups, fields)])


def map_web(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "web")
    props = ctx.feature["properties"]
    params = _common(ctx, props, "web", WEB)
    _flag(props, "is_extended", "web", WEB)
    picks = _picked_curves(ctx, "web", WEB)
    refs = curve_refs(ctx, picks, "web", WEB)
    index = picks[0]["sketch_index"]
    params["sketch"] = refs[0][0]
    ids = {pick["curve_id"]: curve for pick, (_, curve) in zip(picks, refs)}
    recorded = {c["id"]: c for c in ctx.bundle.sketch(index)["curves"]}
    groups = chains([recorded[p["curve_id"]] for p in picks])
    steps = _built(ctx, _web_trials(ctx, params, groups, ids, index), params["participants"][0], "web")
    if steps[0]["params"].get("start_mode") == "distance":
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): the ends of the web have a fixed length, "
                            "so they do not follow the walls when these move")
    return steps


def register(mappers: dict) -> None:
    mappers["Rib"] = map_rib
    mappers["Web"] = map_web
