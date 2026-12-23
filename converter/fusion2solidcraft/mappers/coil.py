"""Coil to solid.coil. The Fusion API gives no section, section position or turn direction, so they come from the faces:
the two end caps and the box of the coil. A coil around the Z axis with a circular section and no taper, that makes a
new body, converts."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from ..context import FeatureContext, NotMapped
from .feature_bodies import feature_bodies
from .primitive_common import faces_of, point_mm, size

COMMAND = "solid.coil"
# A cm length from the faces agrees with a parameter within this.
TOL = 1e-4
POSITIONS = {-1: "inside", 0: "center", 1: "outside"}


def _owned(ctx: FeatureContext) -> Dict[str, float]:
    """The values of the model parameters of the coil, by role."""
    return {p["role"]: p["value"] for p in ctx.bundle.parameters()
            if p["kind"] != "user" and p.get("owner") == ctx.index and p.get("role")}


def _caps(faces: List[dict]) -> Tuple[dict, dict]:
    """The two end caps of a circular section, the lower one first."""
    caps = [f for f in faces if f["surface"] == "Plane" and len(f["circles"]) == 1]
    if len(caps) != 2 or abs(caps[0]["circles"][0]["radius_cm"] - caps[1]["circles"][0]["radius_cm"]) > TOL:
        raise NotMapped("only a coil with a circular section is converted", COMMAND)
    if any(abs(c["normal"][2]) > TOL for c in caps):
        raise NotMapped("the coil is not around the Z axis", COMMAND)
    low, high = sorted(caps, key=lambda c: c["circles"][0]["center_cm"][2])
    return low, high


def _axis(faces: List[dict], section: float) -> Tuple[List[float], float]:
    """Where the Z axis of the coil is, and the radius of its helix, from the box around the faces. A full turn or more
    makes the box as wide as the coil in X and in Y."""
    low = [min(f["box_cm"][i] for f in faces) for i in range(2)]
    high = [max(f["box_cm"][i + 3] for f in faces) for i in range(2)]
    radius = (high[0] - low[0]) / 2 - section
    if abs((high[1] - low[1]) / 2 - section - radius) > TOL:
        raise NotMapped("the faces of the coil do not give its axis", COMMAND)
    return [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2], radius


def _position(radius: float, diameter: float, section: float) -> str:
    offset = radius - diameter / 2
    step = round(offset / section)
    if step not in POSITIONS or abs(offset - step * section) > TOL:
        raise NotMapped("the faces of the coil do not agree with its diameter", COMMAND)
    return POSITIONS[step]


def _turns(values: Dict[str, float], rise: float) -> float:
    """The number of turns, from the two of revolutions, height and pitch that Fusion has for this coil."""
    revolutions, height, pitch = (values.get(role) for role in ("Revolutions", "Height", "Pitch"))
    if rise <= TOL:
        raise NotMapped("a spiral coil is not converted", COMMAND)
    if revolutions is None and height and pitch:
        revolutions = height / pitch
    total = height if height is not None else (revolutions or 0) * (pitch or 0)
    if not revolutions or abs(total - rise) > TOL:
        raise NotMapped("the faces of the coil do not agree with its height", COMMAND)
    if revolutions < 1:
        raise NotMapped("a coil of less than one turn is not converted", COMMAND)
    return revolutions


def _direction(low: dict, high: dict, axis: List[float], turns: float) -> Tuple[float, bool]:
    """The start angle in degrees and whether the coil turns clockwise. The normal of the lower cap points back from the
    way the wire goes, and the upper cap must be where that many turns end."""
    start, end = ([c["circles"][0]["center_cm"][i] - axis[i] for i in range(2)] for c in (low, high))
    clockwise = start[0] * -low["normal"][1] - start[1] * -low["normal"][0] < 0
    angle = math.atan2(start[1], start[0])
    reached = angle + (-1 if clockwise else 1) * turns * 2 * math.pi
    if abs(math.remainder(reached - math.atan2(end[1], end[0]), 2 * math.pi)) > 1e-3:
        raise NotMapped("the ends of the coil do not agree with its number of turns", COMMAND)
    return round(math.degrees(angle), 9) + 0.0, clockwise


def _sizes(ctx: FeatureContext, values: Dict[str, float]) -> Dict[str, str]:
    """The two of revolutions, height and pitch that Fusion has, linked to their parameters."""
    fields = {}
    if "Revolutions" in values:
        fields["revolutions"] = ctx.params.expr_for(ctx.index, "Revolutions")
    for field, role in (("height", "Height"), ("pitch", "Pitch")):
        if role in values:
            fields[field] = size(ctx, field, values[role], (role,))
    return fields


def map_coil(ctx: FeatureContext) -> List[dict]:
    faces = faces_of(ctx, "coil", COMMAND, ("Plane", "NurbsSurface"))
    values = _owned(ctx)
    if abs(values.get("TaperAngle", 0.0)) > TOL:
        raise NotMapped("the coil has a taper angle, and solid.coil has none", COMMAND)
    if any(ctx.bodies.has(b["token"]) for b in ctx.result_bodies()):
        raise NotMapped("a coil that joins, cuts or intersects a body is not converted", COMMAND)
    low, high = _caps(faces)
    section = low["circles"][0]["radius_cm"]
    # The turns come first: a spiral or a part of a turn has no box that gives the axis.
    turns = _turns(values, high["circles"][0]["center_cm"][2] - low["circles"][0]["center_cm"][2])
    axis, radius = _axis(faces, section)
    angle, clockwise = _direction(low, high, axis, turns)
    params = {"name": ctx.feature["name"], "base": point_mm(axis + [low["circles"][0]["center_cm"][2]]),
              "diameter": size(ctx, "diameter", values.get("Diameter", 0.0), ("Diameter",)),
              "section_size": size(ctx, "section size", 2 * section, ("SectionSize",)), "section": "circular",
              "section_position": _position(radius, values.get("Diameter", 0.0), section), **_sizes(ctx, values),
              "start_angle": f"{angle:.12g} deg", "clockwise": clockwise, "operation": "new",
              **feature_bodies(ctx, "new")}
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Coil"] = map_coil
