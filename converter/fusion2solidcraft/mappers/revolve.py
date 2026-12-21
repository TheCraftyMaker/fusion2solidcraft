"""Revolve to solid.revolve, or to surface.revolve for a surface revolve.

The record is the add-in's Revolve record, pinned by `revolve_properties` in schema/features/revolve.schema.json. The picks
with the role `profile` are the profiles (sketch regions or planar body faces). The one pick with the role `axis` is the
axis: a sketch line, an origin or construction axis, a straight edge, or a cylinder, cone or torus face. The picks with the
role `participant` are the target bodies of a join, cut or intersect; with none, every body the revolve touches takes part,
as in Fusion. The pick with the role `to` is the target of a to-object extent.

A to-object extent with an offset or a direction hint, an operation that makes a new component, and a record that has
read_errors or unreadable_picks make the feature fall back.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..picks import resolve_body, resolve_edge, resolve_face, resolve_profile
from ..units import is_formula, point_mm, rad_to_deg

SUGGESTION = "solid.revolve"
OPERATIONS = {"NewBody": "new", "Join": "join", "Cut": "cut", "Intersect": "intersect"}
WORLD_AXES = {"X Axis": 0, "Y Axis": 1, "Z Axis": 2}
AXIS_SURFACES = ("Cylinder", "Cone", "Torus")


def _required(props: dict, key: str, what: str):
    value = props.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the revolve", SUGGESTION)
    return value


def _angle(ctx: FeatureContext, angle: dict) -> str:
    """An angle field: the recorded expression with its parameters renamed, or the recorded value in degrees for an
    expression of numbers only, which Fusion reads in the unit of the design."""
    text = (angle.get("expression") or "").strip()
    if text and not is_formula(text):
        return ctx.params.convert(text)
    return f"{rad_to_deg(angle['value'])} deg"


def _picks(ctx: FeatureContext, role: str) -> List[dict]:
    return [p for p in ctx.feature.get("picks", []) if p.get("role") == role]


def _profiles(ctx: FeatureContext) -> Dict[str, object]:
    picks = _picks(ctx, "profile")
    if not picks:
        raise NotMapped("the revolve records no profile", SUGGESTION)
    if all(p["kind"] == "face" for p in picks):
        return {"faces": [resolve_face(ctx, p) for p in picks]}
    if any(p["kind"] != "profile" for p in picks):
        raise NotMapped("the revolve mixes sketch profiles and body faces, or picks an entity that is no profile", SUGGESTION)
    sketches = {p.get("sketch_index") for p in picks}
    if len(sketches) != 1:
        raise NotMapped("the revolve uses profiles of more than one sketch", "one solid.revolve per sketch")
    index = sketches.pop()
    name = ctx.sketches.get(index)
    if name is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", SUGGESTION)
    return {"sketch": name, "profiles": [resolve_profile(ctx, p) for p in picks], "exact_regions": True}


def _axis(ctx: FeatureContext) -> object:
    picks = _picks(ctx, "axis")
    if len(picks) != 1:
        raise NotMapped(f"the revolve records {len(picks)} axes, one is needed", SUGGESTION)
    pick = picks[0]
    kind = pick["kind"]
    if kind == "sketch_curve":
        ref = ctx.sketch_ref(pick["sketch_index"], pick["curve_id"])
        if ref is None:
            raise NotMapped(f"SolidCraft did not draw the axis line {pick['curve_id']} of its sketch", SUGGESTION)
        profiles = _picks(ctx, "profile")
        if profiles and profiles[0].get("sketch_index") == pick["sketch_index"]:
            return ref[1]
        return {"sketch": ctx.sketches[pick["sketch_index"]], "curve": ref[1]}
    if kind == "axis":
        index = WORLD_AXES.get(pick["name"])
        direction = pick.get("direction")
        if index is not None and direction and math.isclose(abs(direction[index]), 1.0, abs_tol=1e-9):
            return {"type": "world", "axis": "XYZ"[index]}
        return pick["name"]
    if kind == "edge":
        return {"edge": resolve_edge(ctx, pick)}
    if kind == "face":
        if pick.get("surface") not in AXIS_SURFACES:
            raise NotMapped(f"a {pick.get('surface')} face has no axis of revolution", SUGGESTION)
        return {"face": resolve_face(ctx, pick)}
    raise NotMapped(f"a {kind} pick has no mapping as the axis of a revolve", SUGGESTION)


def _target(ctx: FeatureContext, extent: dict) -> object:
    """The `to` of a to-object extent. SolidCraft turns up to the target itself, so an offset or a direction hint of
    Fusion has no mapping."""
    picks = _picks(ctx, "to")
    if len(picks) != 1:
        raise NotMapped(f"the to-object extent records {len(picks)} targets, one is needed", SUGGESTION)
    offset = _required(extent, "offset", "offset of the target")
    if abs(offset.get("value", 0.0)) > 1e-12:
        raise NotMapped("a to-object extent with an offset has no mapping", "solid.revolve with an offset target")
    if extent.get("direction_hint"):
        raise NotMapped("a to-object extent with a direction hint has no mapping", SUGGESTION)
    pick = picks[0]
    kind = pick["kind"]
    if kind == "plane":
        return {"plane": pick["name"]}
    if kind == "construct_point":
        return {"construct_point": pick["name"]}
    if kind == "face":
        return resolve_face(ctx, pick)
    if kind in ("vertex", "point"):
        return point_mm(pick["point_cm"])
    raise NotMapped(f"a {kind} pick has no mapping as the target of a revolve", SUGGESTION)


def _extent(ctx: FeatureContext, extent: dict, solid: bool) -> Dict[str, object]:
    kind = extent.get("type")
    if kind == "AngleExtentDefinition":
        params: Dict[str, object] = {"angle": _angle(ctx, _required(extent, "angle", "angle"))}
        if _required(extent, "is_symmetric", "symmetric flag"):
            params["direction"] = "symmetric"
        return params
    if kind == "TwoSidesAngleExtentDefinition":
        return {"angle": _angle(ctx, _required(extent, "angle_one", "first angle")),
                "angle2": _angle(ctx, _required(extent, "angle_two", "second angle"))}
    if kind == "ToEntityExtentDefinition" and solid:
        return {"to": _target(ctx, extent)}
    raise NotMapped(f"the extent {kind} has no mapping", SUGGESTION if solid else "surface.revolve with an angle")


def _bodies(ctx: FeatureContext, op: str) -> Dict[str, object]:
    """The bodies that a join, cut or intersect changes, or the names of the bodies that a new-body revolve makes."""
    targets = [resolve_body(ctx, p) for p in _picks(ctx, "participant")]
    if op != "new":
        return {"targets": targets} if targets else {"all_bodies_touched": True}
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in ctx.result_bodies()
             if not ctx.bodies.has(b["token"])]
    if len(names) == 1:
        return {"body_name": names[0]}
    return {"body_names": names} if names else {}


def map_revolve(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "revolve")
    operation = _required(props, "operation", "operation")
    ensure_named("operation", operation, SUGGESTION)
    op = OPERATIONS.get(operation)
    if op is None:
        raise NotMapped(f"the operation {operation} has no mapping", "solid.revolve with operation new_component")
    solid = _required(props, "is_solid", "solid flag")
    if not solid and op != "new":
        raise NotMapped(f"a surface revolve with the operation {operation} has no mapping", "surface.revolve")

    params: Dict[str, object] = {"name": ctx.feature["name"]}
    params.update(_profiles(ctx))
    params["axis"] = _axis(ctx)
    if solid:
        params["operation"] = op
    params.update(_extent(ctx, _required(props, "extent", "extent"), solid))
    params.update(_bodies(ctx, op) if solid else {k: v for k, v in _bodies(ctx, op).items() if k.startswith("body")})
    return [{"command": "solid.revolve" if solid else "surface.revolve", "params": params}]


def register(mappers: dict) -> None:
    mappers["Revolve"] = map_revolve
