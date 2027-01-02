"""Curves of a 3D sketch that leave the sketch plane."""

from __future__ import annotations

import math
from typing import List, Optional

from .curve_match import spline_point
from .sketch_geometry import norm_type
from .sketch_state import Step
from .units import point_mm
from .vectors import cross

FLAT = 1e-7  # cm
_POINTS = ("start", "end", "center")
_SAMPLES = 48
SPACE_ON: Step = {"command": "sketch.options", "params": {"sketch_3d": True}}


def leaves_plane(curve: dict) -> bool:
    """True when the curve does not lie in the sketch plane."""
    g = curve["geometry"]
    points = [g[k] for k in _POINTS if isinstance(g.get(k), list)] + list(g.get("control_points") or [])
    normal = g.get("normal")
    tilted = isinstance(normal, list) and math.hypot(normal[0], normal[1]) > FLAT
    return tilted or any(len(p) > 2 and abs(p[2]) > FLAT for p in points)


def _world(point: List[float], transform: List[float]) -> List[float]:
    return point_mm([sum(transform[4 * r + c] * point[c] for c in range(3)) + transform[4 * r + 3] for r in range(3)])


def _arc_middle(g: dict) -> List[float]:
    angle = (g["start_angle"] + g["end_angle"]) / 2
    x, y = g["reference_vector"], cross(g["normal"], g["reference_vector"])
    return [c + g["radius"] * (math.cos(angle) * a + math.sin(angle) * b) for c, a, b in zip(g["center"], x, y)]


def is_sampled(curve: dict) -> bool:
    """True for a curve that `space_step` draws through points on it, because SolidCraft has no exact form of it."""
    return bool(curve["geometry"].get("control_points"))


def space_step(curve: dict, sid: Optional[str], transform: List[float]) -> Optional[Step]:
    """The step that draws the curve in space, or None for a curve type that SolidCraft does not draw there."""
    g, kind = curve["geometry"], norm_type(curve["type"])
    if kind == "line":
        return {"command": "sketch.line3d", "params": {"points": [_world(g[k], transform) for k in ("start", "end")], "ids": sid}}
    if kind == "arc":
        places = {"start": g["start"], "through": _arc_middle(g), "end": g["end"]}
        return {"command": "sketch.arc3d", "params": {**{k: _world(p, transform) for k, p in places.items()}, "id": sid}}
    if is_sampled(curve) and not g.get("periodic") and g.get("knots"):
        lo, hi = g["knots"][0], g["knots"][-1]
        points = [spline_point(g, lo + (hi - lo) * i / _SAMPLES) for i in range(_SAMPLES + 1)]
        return {"command": "sketch.spline3d", "params": {"points": [_world(p, transform) for p in points]}}
    return None
