"""Box to solid.box. solid.box has no rotation, so a box with a tilted face falls back."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped
from .primitive_common import TOL_CM, bodies_and_operation, dot, faces_of, minus, point_mm, size

COMMAND = "solid.box"
SIZE_FIELDS = ("length", "width", "height")


def map_box(ctx: FeatureContext) -> List[dict]:
    faces = faces_of(ctx, "box", COMMAND, ("Plane",))
    if any(max(abs(v) for v in f["normal"]) < 1.0 - TOL_CM for f in faces):
        raise NotMapped("the box is tilted against the axes, and solid.box has no rotation", COMMAND)
    low = [min(f["box_cm"][i] for f in faces) for i in range(3)]
    high = [max(f["box_cm"][i + 3] for f in faces) for i in range(3)]
    if any(h - l <= TOL_CM for l, h in zip(low, high)):
        raise NotMapped("the faces of the box do not give its size", COMMAND)
    centre = [(l + h) / 2 for l, h in zip(low, high)]
    params = {"name": ctx.feature["name"], "corner": point_mm(low)}
    params.update({field: size(ctx, h - l) for field, l, h in zip(SIZE_FIELDS, low, high)})
    params.update(bodies_and_operation(ctx, faces, lambda f: dot(f["normal"], minus(centre, f["point_cm"])) > 0))
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Box"] = map_box
