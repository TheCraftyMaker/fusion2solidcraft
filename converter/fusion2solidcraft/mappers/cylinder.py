"""Cylinder to solid.cylinder. The axis and the radius come from the round face, and the two ends from its circles and
from the flat faces across the axis."""

from __future__ import annotations

import math
from typing import List

from ..context import FeatureContext, NotMapped
from .primitive_common import TOL_CM, bodies_and_operation, dot, faces_of, minus, point_mm, size

COMMAND = "solid.cylinder"
AXES = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}


def _unit(vector) -> List[float]:
    """The unit vector of the axis, turned so that its largest part is positive."""
    length = math.sqrt(dot(vector, vector))
    largest = max(vector, key=abs)
    return [v / length * math.copysign(1.0, largest) for v in vector]


def _radial(point, origin, axis) -> list:
    """The part of the point across the axis, from the axis."""
    offset = minus(point, origin)
    along = dot(offset, axis)
    return [o - along * a for o, a in zip(offset, axis)]


def _axis_field(axis):
    for name, world in AXES.items():
        if math.dist(axis, world) <= TOL_CM:
            return name
    return list(axis)


def _ends(faces: List[dict], origin, axis, radius: float) -> List[float]:
    """Where the cylinder starts and stops along the axis, from its origin."""
    found = [dot(minus(c["center_cm"], origin), axis) for f in faces for c in f["circles"]
             if abs(c["radius_cm"] - radius) <= TOL_CM
             and math.hypot(*_radial(c["center_cm"], origin, axis)) <= TOL_CM]
    found += [dot(minus(f["point_cm"], origin), axis) for f in faces
              if f["surface"] == "Plane" and abs(dot(f["normal"], axis)) >= 1.0 - TOL_CM]
    if not found or max(found) - min(found) <= TOL_CM:
        raise NotMapped("the faces of the cylinder do not give its height", COMMAND)
    return [min(found), max(found)]


def map_cylinder(ctx: FeatureContext) -> List[dict]:
    faces = faces_of(ctx, "cylinder", COMMAND, ("Cylinder", "Plane"))
    round_faces = [f for f in faces if f["surface"] == "Cylinder"]
    if not round_faces:
        raise NotMapped("the cylinder has no round face", COMMAND)
    origin, axis, radius = round_faces[0]["origin_cm"], _unit(round_faces[0]["axis"]), round_faces[0]["radius_cm"]
    for f in round_faces[1:]:
        if abs(f["radius_cm"] - radius) > TOL_CM or math.hypot(*_radial(f["origin_cm"], origin, axis)) > TOL_CM:
            raise NotMapped("the round faces of the cylinder are not on one cylinder", COMMAND)
    low, high = _ends(faces, origin, axis, radius)

    def inward(face):
        if face["surface"] == "Plane":
            middle = [o + (low + high) / 2 * a for o, a in zip(origin, axis)]
            return dot(face["normal"], minus(middle, face["point_cm"])) > 0
        return dot(face["normal"], _radial(face["point_cm"], origin, axis)) < 0

    params = {"name": ctx.feature["name"], "base": point_mm([o + low * a for o, a in zip(origin, axis)]),
              "axis": _axis_field(axis), "diameter": size(ctx, "diameter", 2 * radius, ("Diameter",)),
              "height": size(ctx, "height", high - low, ("Height",))}
    params.update(bodies_and_operation(ctx, faces, inward))
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Cylinder"] = map_cylinder
