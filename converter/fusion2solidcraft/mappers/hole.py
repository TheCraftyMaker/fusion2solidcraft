"""Hole to solid.hole.

The record is the add-in's Hole record, pinned by `hole_properties` in schema/features/hole.schema.json. The picks with the
role `participant` are the bodies that the hole drills, `to` is the target of a to-object extent, and `ref1`, `ref2` and
`center` are the edges of a placement. Where the hole starts is in hole_placement.py.

A target that is a body, an offset from the target, a thread offset, and a record that has read_errors or
unreadable_picks make the feature fall back.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete
from ..picks import resolve_body
from ..units import cm_to_mm
from .extent_fields import angle_field, to_target
from .hole_placement import SUGGESTION, placements

HOLE_TYPES = {"Simple": "simple", "Counterbore": "counterbore", "Countersink": "countersink"}
TAP_TYPES = ("Simple", "Clearance", "Tapped", "TaperTapped")
DISTANCE = "DistanceExtentDefinition"
THROUGH_ALL = ("ThroughAllExtentDefinition", "AllExtentDefinition")
TO_ENTITY = ("ToEntityExtentDefinition", "OneSideToExtentDefinition")
ZERO_CM = 1e-9
# The ISO 273 clearance diameter in mm of each metric screw size: close, normal and loose fit.
ISO_273 = {"M1.6": (1.7, 1.8, 2), "M2": (2.2, 2.4, 2.6), "M2.5": (2.7, 2.9, 3.1), "M3": (3.2, 3.4, 3.6),
           "M4": (4.3, 4.5, 4.8), "M5": (5.3, 5.5, 5.8), "M6": (6.4, 6.6, 7), "M8": (8.4, 9, 10), "M10": (10.5, 11, 12),
           "M12": (13, 13.5, 14.5), "M14": (15, 15.5, 16.5), "M16": (17, 17.5, 18.5), "M20": (21, 22, 24),
           "M24": (25, 26, 28)}
FITS = ("Close", "Normal", "Loose")


def _required(record: dict, key: str, what: str):
    value = record.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the hole", SUGGESTION)
    return value


def _sizes(ctx: FeatureContext, props: dict) -> Dict[str, object]:
    kind = props.get("hole_type")
    if kind not in HOLE_TYPES:
        raise NotMapped(f"the hole type {kind} has no mapping", SUGGESTION)
    params: Dict[str, object] = {"type": HOLE_TYPES[kind]}
    if kind == "Counterbore":
        params["cb_diameter"] = ctx.length(None, props.get("cb_diameter"))
        params["cb_depth"] = ctx.length(None, props.get("cb_depth"))
    if kind == "Countersink":
        params["cs_diameter"] = ctx.length(None, props.get("cs_diameter"))
        params["cs_angle"] = angle_field(ctx, _required(props, "cs_angle", "countersink angle"))
    return params


def _extent(ctx: FeatureContext, props: dict) -> Dict[str, object]:
    extent = _required(props, "extent", "extent")
    kind = extent.get("type")
    if kind in THROUGH_ALL:
        return {}
    params: Dict[str, object] = {"tip_angle": angle_field(ctx, _required(props, "tip_angle", "tip angle"))}
    if kind == DISTANCE:
        params["depth"] = ctx.length(None, extent.get("distance"))
        return params
    if kind in TO_ENTITY:
        offset = extent.get("offset")
        if offset and abs(offset["value"]) > ZERO_CM:
            raise NotMapped("a hole to an object with an offset from it has no mapping", SUGGESTION)
        params["to"] = to_target(ctx, "hole", SUGGESTION)
        if props["tip_angle"]["value"] < math.pi - 1e-6:
            ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): SolidCraft ends a hole to an object "
                                "flat, and Fusion puts the drill point past the object. The two differ where material lies there")
        return params
    raise NotMapped(f"the extent {kind} has no mapping", SUGGESTION)


def _thread(ctx: FeatureContext, props: dict) -> Dict[str, object]:
    thread = props.get("thread")
    if not thread or not thread.get("designation"):
        raise NotMapped("Fusion did not give the thread of the tapped hole", SUGGESTION)
    if thread.get("is_modeled") is None or thread.get("is_full_length") is None:
        raise NotMapped("Fusion did not give the thread settings of the tapped hole (modeled and length)", SUGGESTION)
    params: Dict[str, object] = {"thread": thread["designation"].strip()}
    if thread.get("class"):
        params["thread_class"] = thread["class"]
    if thread.get("is_right_handed") is False:
        params["hand"] = "left"
    if thread.get("is_modeled"):
        params["modeled"] = True
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): SolidCraft cuts a modeled thread in its "
                            "own form, which can differ from Fusion's")
    if thread.get("is_full_length") is False:
        offset = thread.get("offset")
        if offset and abs(offset["value"]) > ZERO_CM:
            raise NotMapped("solid.hole has no thread offset", "solid.hole, then solid.thread")
        params["thread_depth"] = ctx.length(None, thread.get("length"))
    # A taper thread takes SolidCraft's drill, which is the size at the small end. Fusion drills a straight tapped hole at
    # the minor diameter of the thread.
    if props.get("tap_type") != "TaperTapped":
        if thread.get("minor_diameter_cm"):
            params["diameter"] = f"{cm_to_mm(thread['minor_diameter_cm']):.6g} mm"
        else:
            ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): Fusion did not give the minor "
                                "diameter of the thread, so the tapped hole takes SolidCraft's standard drill")
    return params


def _iso_clearance(props: dict) -> Dict[str, object]:
    """clearance and fit, when Fusion's diameter is the ISO 273 diameter of that size and fit, else an empty dict."""
    info = props.get("clearance") or {}
    size, fit, diameter = info.get("size"), info.get("fit"), props.get("diameter")
    if "ISO" not in (info.get("standard") or "").upper() or size not in ISO_273 or fit not in FITS or not diameter:
        return {}
    if abs(cm_to_mm(diameter["value"]) - ISO_273[size][FITS.index(fit)]) > 1e-6:
        return {}
    return {"clearance": size, "fit": fit.lower()}


def _bore(ctx: FeatureContext, props: dict) -> Dict[str, object]:
    """The diameter, or the thread or clearance that gives it."""
    tap = props.get("tap_type")
    if tap not in TAP_TYPES:
        raise NotMapped(f"the tap type {tap} has no mapping", SUGGESTION)
    if tap in ("Tapped", "TaperTapped"):
        return _thread(ctx, props)
    if tap == "Clearance":
        params = _iso_clearance(props)
        if params:
            return params
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): the clearance hole keeps Fusion's "
                            "diameter and not its fastener")
    return {"diameter": ctx.length(None, props.get("diameter"))}


def map_hole(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "hole")
    params: Dict[str, object] = {}
    params.update(_sizes(ctx, props))
    params.update(_bore(ctx, props))
    params.update(_extent(ctx, props))
    targets = [resolve_body(ctx, p) for p in ctx.body_picks("participant")]
    if targets:
        params["targets"] = targets
    steps = []
    name = ctx.feature["name"]
    for n, placement in enumerate(placements(ctx, props, targets or [sc for _, sc in ctx.bodies.items()])):
        if "to" in params and placement.get("from_position"):
            raise NotMapped("a hole to an object that starts off every face has no mapping", SUGGESTION)
        step = {"name": name if n == 0 else f"{name} ({n + 1})", **placement, **params}
        steps.append({"command": "solid.hole", "params": step})
    return steps


def register(mappers: dict) -> None:
    mappers["Hole"] = map_hole
