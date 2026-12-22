"""The extents, the taper and the start of an extrude.

A Fusion offset on a to-entity extent or a from-entity start goes along the normal of the target. SolidCraft's to_offset
goes further along the extrusion, and its start_offset goes along the sketch normal, so the sign follows the normals.
"""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped
from ..picks import resolve_face
from ..units import point_mm
from .extrude_direction import dot, profile_normal, start_point, vector
from .extent_fields import angle_field

SUGGESTION = "solid.extrude"
STARTS = ("ProfilePlaneStartDefinition", "OffsetStartDefinition", "FromEntityStartDefinition")


def required(props: dict, key: str, what: str):
    value = props.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the extrude", SUGGESTION)
    return value


def _signed(ctx: FeatureContext, offset: dict, along: float) -> str:
    text = ctx.length(None, offset)
    return text if along > 0 else f"-({text})"


def _target(ctx: FeatureContext, role: str, what: str = "extent") -> object:
    """The `to` or `from` of the pick with this role: a point, a face point or a plane that the feature follows."""
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == role]
    if len(picks) != 1:
        again = "" if picks else ": export the design again"
        raise NotMapped(f"the {what} records {len(picks)} targets, one is needed{again}", SUGGESTION)
    pick = picks[0]
    kind = pick["kind"]
    if kind == "face":
        return resolve_face(ctx, pick)
    if kind == "plane":
        return {"plane": pick["name"]}
    if kind == "construct_point":
        return {"construct_point": pick["name"]}
    if kind in ("vertex", "point"):
        return point_mm(pick["point_cm"])
    raise NotMapped(f"an extrude to or from a {kind} has no mapping", "solid.extrude with to or from a face")


def _nonzero(value: dict) -> bool:
    return abs((value or {}).get("value") or 0.0) > 1e-9


def _to_entity(ctx: FeatureContext, extent: dict, second: bool) -> Dict[str, object]:
    if "is_minimum_solution" not in extent:
        raise NotMapped("the bundle records no target for the ToEntityExtentDefinition: export the design again", SUGGESTION)
    if not extent["is_minimum_solution"]:
        raise NotMapped("an extrude to the far side of an entity has no mapping", "solid.extrude with to")
    suffix = "2" if second else ""
    side: Dict[str, object] = {"to" + suffix: _target(ctx, "to" + suffix)}
    offset = extent.get("offset")
    if _nonzero(offset):
        normal, point = extent.get("entity_normal"), extent.get("entity_point_cm")
        if not normal or not point:
            raise NotMapped("the offset of a to extent needs a flat target, whose normal gives its direction", SUGGESTION)
        along = dot(normal, vector(start_point(ctx), point))
        if abs(along) < 1e-9:
            raise NotMapped("the extrude starts on the target, so the direction of the offset is not known", SUGGESTION)
        side["to_offset" + suffix] = _signed(ctx, offset, along)
    return side


def side_fields(ctx: FeatureContext, extent: dict, second: bool, one_side: bool = False) -> Dict[str, object]:
    """The fields of one side. `second` names the second side of a two-sided extrude."""
    kind = extent.get("type")
    if kind == "DistanceExtentDefinition":
        role = "AgainstDistance" if second else "AlongDistance"
        return {"distance2" if second else "distance": ctx.length(role, extent.get("distance"))}
    if kind == "ToEntityExtentDefinition":
        return _to_entity(ctx, extent, second)
    if kind == "AllExtentDefinition":
        direction = extent.get("direction")
        if direction != "Positive" and not (one_side and direction == "Negative"):
            raise NotMapped(f"a through-all extent with the direction {direction} has no mapping",
                            "solid.extrude with through_all")
        side: Dict[str, object] = {"through_all2" if second else "through_all": True}
        if direction == "Negative":
            side["direction"] = "negative"
        return side
    raise NotMapped(f"the extent {kind} has no mapping", "solid.extrude with a distance, to or through_all")


def _symmetric(ctx: FeatureContext, one: dict) -> Dict[str, object]:
    params = side_fields(ctx, one, False)
    if not isinstance(one.get("isFullLength"), bool):
        raise NotMapped("the symmetric extent has no isFullLength, so its distance may be whole or half",
                        "solid.extrude with direction symmetric")
    params["direction"] = "symmetric"
    params["convention"] = "total_distance" if one["isFullLength"] else "legacy_per_side"
    return params


def _target_point(ctx: FeatureContext, extent: dict) -> List[float]:
    pick = next(p for p in ctx.feature["picks"] if p.get("role") == "to")
    point = extent.get("entity_point_cm") or pick.get("point_cm")
    if not point:
        raise NotMapped("the target of the two-sided to extent records no point, so its side is not known", SUGGESTION)
    return point


def _two_sides(ctx: FeatureContext, props: dict, one: dict) -> Dict[str, object]:
    params = side_fields(ctx, one, False)
    params.update(side_fields(ctx, required(props, "extent_two", "second extent"), True))
    if "to" in params and dot(profile_normal(ctx), vector(start_point(ctx), _target_point(ctx, one))) < 0:
        params["direction"] = "negative"
    return params


def extents(ctx: FeatureContext, props: dict, extent_type: str, one: dict) -> Dict[str, object]:
    if extent_type == "OneSide":
        return side_fields(ctx, one, False, one_side=True)
    if extent_type == "TwoSides":
        return _two_sides(ctx, props, one)
    if extent_type == "Symmetric":
        return _symmetric(ctx, one)
    raise NotMapped(f"the extent type {extent_type} has no mapping", SUGGESTION)


def _angle_of(props: dict, key: str) -> dict:
    taper = props.get(key)
    if taper is None or taper.get("value") is None:
        raise NotMapped("Fusion did not give the taper angle of the extrude", "solid.extrude with taper")
    return taper


def taper_fields(ctx: FeatureContext, props: dict, extent_type: str) -> Dict[str, object]:
    """taper, and taper2 for two sides. SolidCraft's taper2 defaults to taper, so both are sent when either is set.
    A positive angle widens the far end, in Fusion as in SolidCraft."""
    angles = [_angle_of(props, "taper_angle_one")]
    if extent_type == "TwoSides":
        angles.append(_angle_of(props, "taper_angle_two"))
    if not any(abs(a["value"]) > 1e-12 for a in angles):
        return {}
    return {name: angle_field(ctx, angle) for name, angle in zip(("taper", "taper2"), angles)}


def start_fields(ctx: FeatureContext, start: dict) -> Dict[str, object]:
    kind = start.get("type")
    if kind not in STARTS:
        raise NotMapped(f"the start {kind} has no mapping", "solid.extrude with start_offset or from")
    if kind == "ProfilePlaneStartDefinition":
        return {}
    if kind == "OffsetStartDefinition":
        return {"start_offset": ctx.length(None, start.get("offset"))}
    params: Dict[str, object] = {"from": _target(ctx, "from", "start")}
    offset = start.get("offset")
    if _nonzero(offset):
        normal = start.get("entity_normal")
        if not normal:
            raise NotMapped("the offset of a from start needs a flat target, whose normal gives its direction", SUGGESTION)
        params["start_offset"] = _signed(ctx, offset, dot(normal, profile_normal(ctx)))
    return params
