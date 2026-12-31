"""The sketch.dimension parameters of each Fusion dimension type."""

from __future__ import annotations

import math
from typing import List, Optional

from .sketch_entities import entity_point
from .sketch_geometry import norm_type
from .sketch_surfaces import SURFACE_DIMENSIONS

# The sketch.dimension type of each Fusion dimension type. "auto" leaves the type out, so SolidCraft picks it.
DIMENSION_KINDS = {
    "diameter": "diameter",
    "radius": "radius",
    "radial": "radius",
    "angular": "angle",
    "angle": "angle",
    "horizontal": "horizontal",
    "vertical": "vertical",
    "linear": "auto",
    "aligned": "auto",
    "offset": "auto",
    "offsetcurves": "auto",
    "distance": "auto",
    "ellipsemajorradius": "major",
    "ellipseminorradius": "minor",
    "concentriccircle": "auto",
    "tangentdistance": "auto",
    "lineardiameter": "diameter",
    **{kind: "auto" for kind in SURFACE_DIMENSIONS},
}
_TOL = 1e-6  # cm


def orientation(dim: dict, sketch: dict) -> Optional[str]:
    """The direction in which a linear dimension measures two points. A record without `orientation` has it when only the
    distance along one axis is the recorded value."""
    if norm_type(dim["type"]) != "linear" or len(dim["entities"]) != 2:
        return None
    if "orientation" in dim:
        return dim["orientation"]
    a, b = (entity_point(e, sketch) for e in dim["entities"])
    if a is None or b is None or "value" not in dim:
        return None
    size = abs(dim["value"])
    across, up = abs(a[0] - b[0]), abs(a[1] - b[1])
    if abs(math.hypot(across, up) - size) <= _TOL:
        return None
    fits = [name for name, length in (("horizontal", across), ("vertical", up)) if abs(length - size) <= _TOL]
    return fits[0] if len(fits) == 1 else None


def _distance(a: dict, b: dict) -> Optional[float]:
    """The distance between the centres of two entities, or from the centre of one to the line that is the other."""
    if "line" in a or "line" in b:
        line, other = (a["line"], b) if "line" in a else (b["line"], a)
        if "at" not in other:
            return None
        (x0, y0), (x1, y1) = line
        length = math.hypot(x1 - x0, y1 - y0)
        px, py = other["at"]
        return abs((x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)) / length if length else None
    return math.dist(a["at"], b["at"])


def _shape(entity: str, sketch: dict) -> Optional[dict]:
    """A line as its two points, a circle or arc as its centre and radius, a point as a circle of radius 0."""
    place = entity_point(entity, sketch)
    if place is not None:
        return {"at": place, "radius": 0.0}
    curve = next((c for c in sketch["curves"] if c["id"] == entity), None)
    g = curve["geometry"] if curve else {}
    if curve and norm_type(curve["type"]) == "line":
        return {"line": (g["start"][:2], g["end"][:2])}
    return {"at": g["center"][:2], "radius": g["radius"]} if "radius" in g and "center" in g else None


def far_edges(dim: dict, sketch: dict) -> Optional[List[str]]:
    """The circles of a tangent distance that it measures to the far edge. The record does not say which edge it is, so
    the value tells it. None when no choice of edges gives the value."""
    if len(dim["entities"]) != 2 or "value" not in dim:
        return None
    shapes = [_shape(e, sketch) for e in dim["entities"]]
    distance = None if None in shapes else _distance(*shapes)
    if distance is None:
        return None
    radii = [(e, s.get("radius", 0.0)) for e, s in zip(dim["entities"], shapes)]
    for far in ([], [1], [0], [0, 1]):
        size = distance + sum(r if n in far else -r for n, (_, r) in enumerate(radii))
        if all(radii[n][1] for n in far) and abs(abs(size) - abs(dim["value"])) <= _TOL:
            return [radii[n][0] for n in far]
    return None
