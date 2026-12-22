"""The wall of a thin extrude, and the options that a surface extrude can take."""

from __future__ import annotations

from typing import Dict

from ..context import FeatureContext, NotMapped
from .extrude_extents import required
from .extrude_profiles import SUGGESTION, Group

THIN_SIDES = {"Side1": "inside", "Center": "center", "Side2": "outside"}


def thin_fields(ctx: FeatureContext, props: dict, extent_type: str) -> Dict[str, object]:
    location = props.get("thin_wall_location_one")
    if location is None:
        raise NotMapped("the bundle records no thin wall location: export the design again", "solid.extrude with thin")
    side = THIN_SIDES.get(location)
    if side is None:
        raise NotMapped(f"the thin wall location {location} of the extrude has no mapping", "solid.extrude with thin")
    if side != "center" and props.get("thin_profile_has_holes"):
        raise NotMapped("the thin extrude walls a profile with holes on one side, and SolidCraft takes the side of each loop "
                        "from its own inside", "solid.extrude with thin per loop")
    thickness = required(props, "thin_wall_thickness_one", "wall thickness")
    if extent_type == "TwoSides":
        second = required(props, "thin_wall_thickness_two", "second wall thickness")
        if props.get("thin_wall_location_two") != location or abs(second["value"] - thickness["value"]) > 1e-9:
            raise NotMapped("the two sides of the thin extrude have two walls", "one solid.extrude with thin per side")
    return {"thin": True, "thickness": ctx.length(None, thickness), "side": side}


def surface_fields(params: Dict[str, object], op: str, operation: str) -> None:
    """Refuse the options that surface.extrude does not have."""
    if operation != "NewBody":
        raise NotMapped(f"a surface extrude with the operation {operation} has no mapping", "surface.extrude")
    if "taper2" in params:
        raise NotMapped("a surface extrude cannot taper two sides", "surface.extrude with a taper on one side")
    if "through_all" in params or "through_all2" in params:
        raise NotMapped("a surface extrude has no through all", "surface.extrude with a distance")
    if "from" in params or "to2" in params or isinstance(params.get("to"), dict):
        raise NotMapped("a surface extrude cannot take this start or target", "surface.extrude with a distance")


def check_profile_kind(group: Group, thin: bool, solid: bool) -> None:
    if group.kind in ("faces", "text") and (thin or not solid):
        raise NotMapped(f"a thin or surface extrude of {group.kind} has no mapping", SUGGESTION)
