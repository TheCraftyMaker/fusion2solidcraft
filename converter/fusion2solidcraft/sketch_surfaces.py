"""Constraints and dimensions of a sketch to a surface outside it. A plane or a flat face that is square to the sketch projects
into it as one line, and the constraint then goes to that line, which follows the surface."""

from __future__ import annotations

from typing import Optional

from .sketch_curves import BodyName
from .sketch_state import Step
from .units import point_mm

SURFACE_CONSTRAINTS = {
    "coincidenttosurface": "coincident",
    "perpendiculartosurface": "perpendicular",
    "lineonplanarsurface": "collinear",
    "lineparalleltoplanarsurface": "parallel",
}
SURFACE_DIMENSIONS = ("distancebetweenpointandsurface", "distancebetweenlineandplanarsurface")


def surface_key(surface: dict) -> tuple:
    """Constraints with the same key use one projected line."""
    place = surface.get("point_cm") or surface.get("origin_cm") or ()
    return ("surface", surface["kind"], surface.get("body_token") or surface.get("name"), tuple(round(x, 9) for x in place))


def surface_step(surface: dict, body_name: Optional[BodyName]) -> Optional[Step]:
    """The step that projects the surface into the sketch, or None for a surface that does not give one line."""
    if surface["kind"] == "plane":
        ref = {"plane": surface["name"]}
    elif surface["kind"] == "face" and surface.get("surface") == "Plane":
        ref = {"face": point_mm(surface["point_cm"])}
        body = body_name(surface["body_token"]) if body_name is not None and surface.get("body_token") else None
        if body is not None:
            ref["body"] = body
    else:
        return None
    return {"command": "sketch.project", "params": {"ref": ref, "construction": True}}
