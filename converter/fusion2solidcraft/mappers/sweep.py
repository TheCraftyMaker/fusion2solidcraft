"""Sweep to solid.sweep.

The record is the add-in's Sweep record, pinned by schema/features/sweep.schema.json. The picks with the role `profile` are
sketch regions or one planar face. The picks with the role `participant` are the target bodies of a join, cut or
intersect. The record holds the curves of the path and of the guide rail in order.

SolidCraft has no guide surface, no distance along the path and no taper angle, so these fall back. A taper of a circle on
a straight path is the one case that a scale reproduces. A guide rail sets the profile's turn and size, so Fusion ignores
the orientation, twist and taper beside it.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..picks import resolve_face
from ..profile_regions import sketch_regions
from ..units import is_formula, rad_to_deg
from .feature_bodies import feature_bodies
from .path_curves import curve_refs, edge_path

COMMAND = "solid.sweep"
OPERATIONS = {"NewBody": "new", "Join": "join", "Cut": "cut", "Intersect": "intersect"}
SCALE_RANGE = (0.01, 100.0)
TOL_CM = 1e-5


def _required(props: dict, key: str, what: str):
    value = props.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the sweep", COMMAND)
    return value


def _value(angle) -> float:
    return angle["value"] if angle else 0.0


def _profiles(ctx: FeatureContext) -> Dict[str, object]:
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == "profile"]
    if not picks:
        raise NotMapped("the sweep records no profile", COMMAND)
    kinds = {p["kind"] for p in picks}
    if kinds == {"profile"}:
        return sketch_regions(ctx, picks, "sweep", COMMAND)
    if kinds != {"face"} or len(picks) != 1:
        raise NotMapped("the sweep takes sketch profiles or one face as its profile", COMMAND)
    point = resolve_face(ctx, picks[0])
    return {"face": point, "face_body": ctx.bodies.sc_name(picks[0]["body_token"])}


def _entries(refs) -> list:
    """Curve ids, with the sketch of each curve that is not in the sketch of the first one."""
    first = refs[0][0]
    return [curve if sketch == first else {"sketch": sketch, "curve": curve} for sketch, curve in refs]


def _path(ctx: FeatureContext, curves: List[dict]) -> Dict[str, object]:
    kinds = {c.get("kind") for c in curves}
    if kinds == {"sketch_curve"}:
        refs = curve_refs(ctx, curves, "path", COMMAND)
        return {"path_sketch": refs[0][0], "path": _entries(refs)}
    if kinds == {"edge"}:
        return edge_path(ctx, curves, "path", COMMAND)
    raise NotMapped("the path is not all sketch curves or all edges of one body", COMMAND)


def _rail(ctx: FeatureContext, props: dict, curves: List[dict]) -> Dict[str, object]:
    if any(c.get("kind") != "sketch_curve" for c in curves):
        raise NotMapped("SolidCraft takes a guide rail of sketch curves only, and this rail has edges", COMMAND)
    if props.get("direction_flipped"):
        raise NotMapped("the sweep is flipped along its guide rail", COMMAND)
    scaling = _required(props, "profile_scaling", "profile scaling")
    ensure_named("profile scaling", scaling, COMMAND)
    if scaling not in ("Scale", "Stretch"):
        raise NotMapped("SolidCraft cannot follow a guide rail without scaling the profile", COMMAND)
    refs = curve_refs(ctx, curves, "guide rail", COMMAND)
    params: Dict[str, object] = {"rails": [{"sketch": refs[0][0], "curves": _entries(refs)}]}
    if scaling == "Stretch":
        params["rail_fit"] = "stretch"
    return params


def _ensure_whole_path(props: dict) -> None:
    """The sweep must use the whole path: distance one is 1, and distance two is absent or 1. Fusion gives 0 as distance
    two of a closed path."""
    one = _required(props, "distance_one", "distance")["value"]
    two = props.get("distance_two")
    full = (1.0, 0.0) if props.get("path_closed") else (1.0,)
    if not math.isclose(one, 1.0) or (two is not None and two["value"] not in full):
        raise NotMapped("solid.sweep has no distance along the path, and this sweep stops before the end", COMMAND)


def _twist(ctx: FeatureContext, angle: dict) -> str:
    text = (angle.get("expression") or "").strip()
    if text and not is_formula(text):
        return ctx.params.convert(text)
    return f"{rad_to_deg(angle['value'])} deg"


def _taper_scale(ctx: FeatureContext, props: dict, angle: float) -> float:
    """The scale at the far end of a circle that Fusion offsets by `angle` along a straight path."""
    circle, line = props.get("taper_circle"), props.get("path_line")
    if not circle or not line or not any(math.dist(circle["center_cm"], line[end]) <= TOL_CM for end in ("start_cm", "end_cm")):
        raise NotMapped("solid.sweep has no taper angle, and a scale matches it only for a circle at the end of a "
                        "straight path", COMMAND)
    scale = 1.0 + math.dist(line["start_cm"], line["end_cm"]) * math.tan(angle) / circle["radius_cm"]
    if not SCALE_RANGE[0] <= scale <= SCALE_RANGE[1]:
        raise NotMapped(f"the taper needs a scale of {scale:.4g}, outside SolidCraft's {SCALE_RANGE}", COMMAND)
    ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): the taper angle became a fixed scale, "
                        "so a changed parameter does not change it")
    return scale


def _shape(ctx: FeatureContext, props: dict) -> Dict[str, object]:
    """The orientation, twist and taper of a sweep without a guide rail."""
    orientation = _required(props, "orientation", "orientation")
    ensure_named("orientation", orientation, COMMAND)
    params: Dict[str, object] = {"orientation": "parallel"} if orientation == "Parallel" else {}
    twist, taper = _value(props.get("twist_angle")), _value(props.get("taper_angle"))
    one_side = props.get("distance_two") is None or props.get("path_closed")
    if (twist or taper) and not one_side:
        raise NotMapped("the sweep has a twist or a taper on both sides of its profile", COMMAND)
    if twist:
        params["twist"] = _twist(ctx, props["twist_angle"])
    if taper:
        params["scale"] = _taper_scale(ctx, props, taper)
    return params


def map_sweep(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "sweep")
    operation = _required(props, "operation", "operation")
    ensure_named("operation", operation, COMMAND)
    op = OPERATIONS.get(operation)
    if op is None:
        raise NotMapped(f"the operation {operation} has no mapping", "solid.sweep with operation new_component")
    if not _required(props, "is_solid", "solid flag"):
        raise NotMapped("a surface sweep is not converted", "surface.sweep")
    if _required(props, "guide_surfaces", "guide surfaces"):
        raise NotMapped("SolidCraft has no sweep with a guide surface", COMMAND)

    params: Dict[str, object] = {"name": ctx.feature["name"]}
    params.update(_profiles(ctx))
    curves = _required(props, "path", "path")
    if not curves:
        raise NotMapped("the add-in recorded no curves for the path", COMMAND)
    params.update(_path(ctx, curves))
    _ensure_whole_path(props)
    rail = props.get("guide_rail")
    params.update(_rail(ctx, props, rail) if rail else _shape(ctx, props))
    params["operation"] = op
    params.update(feature_bodies(ctx, op))
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Sweep"] = map_sweep
