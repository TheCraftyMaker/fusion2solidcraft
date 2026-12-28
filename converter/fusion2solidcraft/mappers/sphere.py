"""Sphere to solid.sphere."""

from __future__ import annotations

import math
from typing import List

from ..context import FeatureContext, NotMapped
from .primitive_common import TOL_CM, bodies_and_operation, dot, faces_of, minus, point_mm, size

COMMAND = "solid.sphere"


def map_sphere(ctx: FeatureContext) -> List[dict]:
    faces = faces_of(ctx, "sphere", COMMAND, ("Sphere",))
    centre, radius = faces[0]["origin_cm"], faces[0]["radius_cm"]
    if any(abs(f["radius_cm"] - radius) > TOL_CM or math.dist(f["origin_cm"], centre) > TOL_CM for f in faces[1:]):
        raise NotMapped("the faces of the sphere are not on one sphere", COMMAND)
    params = {"name": ctx.feature["name"], "center": point_mm(centre), "diameter": size(ctx, "diameter", 2 * radius, ("Diameter",))}
    params.update(bodies_and_operation(ctx, faces, lambda f: dot(f["normal"], minus(f["point_cm"], centre)) < 0))
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Sphere"] = map_sphere
