"""Extrude to solid.extrude.

The feature record's `properties` use the Fusion API names of ExtrudeFeature:

- `operation`: a FeatureOperations name (`NewBodyFeatureOperation`, `JoinFeatureOperation`, `CutFeatureOperation`,
  `IntersectFeatureOperation`, `NewComponentFeatureOperation`).
- `extentType`: `OneSideFeatureExtentType`, `TwoSidesFeatureExtentType` or `SymmetricFeatureExtentType`.
- `extentOne`, `extentTwo`: `{"type": "DistanceExtentDefinition", "distance": {"expression", "value"}}` or
  `{"type": "AllExtentDefinition"}`, each with an optional `isPositiveDirection`.
- `isFullLength`: for a symmetric extent, true when the distance is the whole thickness.
- `startExtent`: absent, `{"type": "ProfilePlaneStartDefinition"}` or
  `{"type": "OffsetStartDefinition", "offset": {"expression", "value"}}`.
- `taperAngle`: `{"expression", "value"}` in radians.
- `profiles`: a list of `{"kind": "profile", "sketch": <timeline index>, "point_cm": [x, y]}` (a point inside the
  region, in sketch space) or face picks (`{"kind": "face", ...}` as in `picks`) for a profile that is a body face.

Body picks with the role `participant` are the bodies that a join, cut or intersect may change.
Distances come from the model parameters with the roles `AlongDistance` and `AgainstDistance` when the bundle has them.
"""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped
from ..picks import resolve_body, resolve_face
from ..units import point_mm

SUGGESTION = "solid.extrude"

OPERATIONS = {
    "NewBodyFeatureOperation": "new",
    "JoinFeatureOperation": "join",
    "CutFeatureOperation": "cut",
    "IntersectFeatureOperation": "intersect",
}
ONE_SIDE = "OneSideFeatureExtentType"
TWO_SIDES = "TwoSidesFeatureExtentType"
SYMMETRIC = "SymmetricFeatureExtentType"


def _side(ctx: FeatureContext, extent: dict, role: str, second: bool) -> Dict[str, object]:
    kind = (extent or {}).get("type")
    if kind == "DistanceExtentDefinition":
        return {"distance2" if second else "distance": ctx.length(role, extent.get("distance"))}
    if kind == "AllExtentDefinition":
        return {"through_all2" if second else "through_all": True}
    raise NotMapped(f"the extent {kind} has no mapping", "solid.extrude with a distance or through_all")


def _profiles(ctx: FeatureContext, profiles: List[dict]) -> Dict[str, object]:
    if not profiles:
        raise NotMapped("the extrude records no profile", SUGGESTION)
    faces = [p for p in profiles if p.get("kind") == "face"]
    if faces:
        if len(faces) != len(profiles):
            raise NotMapped("the extrude mixes sketch profiles and body faces", SUGGESTION)
        return {"faces": [resolve_face(ctx, p) for p in faces]}
    sketches = {p.get("sketch") for p in profiles}
    if len(sketches) != 1 or None in sketches:
        raise NotMapped("the extrude uses profiles of more than one sketch", "one solid.extrude per sketch")
    index = sketches.pop()
    name = ctx.sketches.get(index)
    if name is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", SUGGESTION)
    points = []
    for p in profiles:
        point = p.get("point_cm")
        if not isinstance(point, list) or len(point) < 2:
            raise NotMapped("a profile has no point inside its region", SUGGESTION)
        points.append({"point": point_mm(point[:2])})
    return {"sketch": name, "profiles": points, "exact_regions": True}


def map_extrude(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    op = OPERATIONS.get(props.get("operation"))
    if op is None:
        raise NotMapped(f"the operation {props.get('operation')} has no mapping", "solid.extrude with operation new_component")
    taper = (props.get("taperAngle") or {}).get("value", 0.0)
    if abs(taper) > 1e-12:
        raise NotMapped("a taper angle has no mapping yet", "solid.extrude with taper")
    start = (props.get("startExtent") or {}).get("type", "ProfilePlaneStartDefinition")
    if start not in ("ProfilePlaneStartDefinition", "OffsetStartDefinition"):
        raise NotMapped(f"the start {start} has no mapping", "solid.extrude with start_offset or from")

    params: Dict[str, object] = {"name": ctx.feature["name"]}
    params.update(_profiles(ctx, props.get("profiles") or []))
    params["operation"] = op

    extent_type = props.get("extentType", ONE_SIDE)
    one = props.get("extentOne") or {}
    if extent_type == ONE_SIDE:
        params.update(_side(ctx, one, "AlongDistance", False))
        if one.get("isPositiveDirection") is False:
            params["direction"] = "negative"
    elif extent_type == TWO_SIDES:
        params.update(_side(ctx, one, "AlongDistance", False))
        params.update(_side(ctx, props.get("extentTwo") or {}, "AgainstDistance", True))
    elif extent_type == SYMMETRIC:
        params.update(_side(ctx, one, "AlongDistance", False))
        params["direction"] = "symmetric"
        params["convention"] = "total_distance" if props.get("isFullLength") else "legacy_per_side"
    else:
        raise NotMapped(f"the extent type {extent_type} has no mapping", SUGGESTION)
    if start == "OffsetStartDefinition":
        params["start_offset"] = ctx.length(None, props["startExtent"].get("offset"))

    targets = [resolve_body(ctx, p) for p in ctx.feature.get("picks", [])
               if p.get("kind") == "body" and p.get("role") == "participant"]
    if targets and op != "new":
        params["targets"] = targets

    if op == "new":
        names = [ctx.bodies.bind(b["token"], b["name"], b.get("component"))
                 for b in ctx.result_bodies() if not ctx.bodies.has(b["token"])]
        if len(names) == 1:
            params["body_name"] = names[0]
        elif names:
            params["body_names"] = names
    return [{"command": "solid.extrude", "params": params}]


def register(mappers: dict) -> None:
    mappers["Extrude"] = map_extrude
