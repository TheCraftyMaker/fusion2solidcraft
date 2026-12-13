"""Construction Plane to a construct.plane.* command.

A bundle that records the definition of the plane goes through mappers/construction.py. This module keeps the path for a
bundle from an add-in that did not (no `definition` in the properties, no picks). There the plane is an offset plane
when its model parameters have the roles AlongDistance and ExtraOffset. Its base plane and its position come from the sketches that
sit on it. Each such sketch records the plane by name, and its transform gives the position of the plane in world cm.
The plane maps only when the sketch plane is parallel to XY, XZ or YZ, and its distance from that plane is the
AlongDistance value, with the sign of the plane or the opposite sign. With no sketch on the plane, the feature falls
back.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from ..context import FeatureContext, NotMapped
from . import construction

SUGGESTION = "construct.plane.offset"
BASES = ("YZ", "XZ", "XY")  # the plane whose normal is the X, Y or Z axis
EPS = 1e-6


def _role_value(ctx: FeatureContext, role: str) -> Optional[dict]:
    for p in ctx.bundle.parameters():
        if p.get("kind") != "user" and p.get("owner") == ctx.index and p.get("role") == role:
            return p
    return None


def _sketch_planes(ctx: FeatureContext, name: str) -> List[Tuple[int, float]]:
    """(axis, position in cm) of each later sketch that records this plane by name."""
    found = []
    for item in ctx.bundle.timeline:
        if item.index <= ctx.index or item.type != "Sketch":
            continue
        try:
            sketch = ctx.bundle.sketch(item.index)
        except KeyError:
            continue
        plane = sketch.get("plane") or {}
        if plane.get("type") != "ConstructionPlane" or plane.get("name") != name:
            continue
        t = sketch["transform"]
        normal, origin = [t[2], t[6], t[10]], [t[3], t[7], t[11]]
        axes = [a for a in range(3) if abs(abs(normal[a]) - 1.0) < EPS]
        if len(axes) != 1:
            raise NotMapped(f"the sketch {sketch['name']} on the plane is not parallel to XY, XZ or YZ", SUGGESTION)
        found.append((axes[0], origin[axes[0]]))
    return found


def map_plane(ctx: FeatureContext) -> List[dict]:
    definition = construction.recorded(ctx)
    if definition is not None:
        return construction.map_construction(ctx, "plane", definition)
    return map_guessed_plane(ctx)


def map_guessed_plane(ctx: FeatureContext) -> List[dict]:
    """A bundle from an add-in that recorded no definition: the plane is guessed from its parameters and sketches."""
    name = ctx.feature["name"]
    along = _role_value(ctx, "AlongDistance")
    if along is None:
        raise NotMapped("the plane has no AlongDistance parameter, so it is not an offset plane", SUGGESTION)
    extra = _role_value(ctx, "ExtraOffset")
    if extra is not None and abs(extra["value"]) > EPS:
        raise NotMapped("an ExtraOffset that is not zero has no mapping", SUGGESTION)
    planes = _sketch_planes(ctx, name)
    if not planes:
        raise NotMapped("no sketch records this plane, so its base plane is not known", SUGGESTION)
    if len({a for a, _ in planes}) != 1 or any(abs(c - planes[0][1]) > EPS for _, c in planes):
        raise NotMapped("the sketches on this plane disagree on its position", SUGGESTION)
    axis, position = planes[0]
    expression = ctx.length("AlongDistance", along)
    if abs(position - along["value"]) <= EPS:
        offset = expression
    elif abs(position + along["value"]) <= EPS:
        offset = f"-({expression})"
    else:
        raise NotMapped(f"the sketches put the plane at {position:g} cm, its distance is {along['value']:g} cm",
                        SUGGESTION)
    return [{"command": "construct.plane.offset", "params": {"base": BASES[axis], "offset": offset, "name": name}}]


def register(mappers: dict) -> None:
    mappers["ConstructionPlane"] = map_plane
    mappers["ConstructionAxis"] = construction.map_axis
    mappers["ConstructionPoint"] = construction.map_point
