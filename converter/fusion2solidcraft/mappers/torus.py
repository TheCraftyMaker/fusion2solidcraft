"""Torus to solid.torus. solid.torus has no axis, so only a torus around the Z axis converts."""

from __future__ import annotations

import math
from typing import List

from ..context import FeatureContext, NotMapped
from .primitive_common import TOL_CM, bodies_and_operation, dot, faces_of, minus, point_mm, size

COMMAND = "solid.torus"


def map_torus(ctx: FeatureContext) -> List[dict]:
    faces = faces_of(ctx, "torus", COMMAND, ("Torus",))
    first = faces[0]
    centre, major, minor = first["origin_cm"], first["radius_cm"], first["minor_radius_cm"]
    if abs(first["axis"][2]) / math.hypot(*first["axis"]) < 1.0 - TOL_CM:
        raise NotMapped("the torus is not around the Z axis, and solid.torus has no axis", COMMAND)
    if any(abs(f["radius_cm"] - major) > TOL_CM or abs(f["minor_radius_cm"] - minor) > TOL_CM
           or math.dist(f["origin_cm"], centre) > TOL_CM for f in faces[1:]):
        raise NotMapped("the faces of the torus are not on one torus", COMMAND)

    def inward(face):
        offset = minus(face["point_cm"], centre)
        flat = [offset[0], offset[1], 0.0]
        length = math.hypot(*flat) or 1.0
        ring = [c + major * v / length for c, v in zip(centre, flat)]
        return dot(face["normal"], minus(face["point_cm"], ring)) < 0

    # major is the radius of the ring, and minor the radius of the tube.
    params = {"name": ctx.feature["name"], "center": point_mm(centre), "major": size(ctx, "major radius", major, ("MajorDiameter",), 0.5),
              "minor": size(ctx, "minor radius", minor, ("MinorDiameter",), 0.5)}
    params.update(bodies_and_operation(ctx, faces, inward))
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Torus"] = map_torus
