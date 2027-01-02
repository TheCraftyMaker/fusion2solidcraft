"""The SolidCraft step that draws one curve or point of a bundle sketch record, and the reference that projects an
edge instead."""

from __future__ import annotations

import math
import re
from typing import Callable, Dict, Optional, Tuple

from .sketch_geometry import elliptical_arc, norm_type, xy
from .units import cm_to_mm, point_mm

Step = Dict[str, object]
BodyName = Callable[[str], Optional[str]]

_SAFE = re.compile(r"[^A-Za-z0-9_]")

# SolidCraft takes the id of a line or an arc from its step. It numbers the other curves of each kind itself.
NAMED_KINDS = ("l", "a")


def curve_kind(curve: dict) -> Optional[str]:
    """The SolidCraft id letter for a curve, or None when it has no mapping."""
    kind = norm_type(curve["type"])
    fixed = {"line": "l", "arc": "a", "circle": "c", "ellipse": "e"}
    if kind in fixed:
        return fixed[kind]
    if kind == "ellipticalarc":
        return "s"
    if kind == "coniccurve" and "rho" in curve["geometry"]:
        return "n"
    g = curve["geometry"]
    if kind == "text" or "control_points" not in g or "knots" not in g:
        return None
    weights = g.get("weights")
    rational = bool(weights) and any(abs(w - 1.0) > 1e-12 for w in weights)
    if g.get("periodic") or (rational and g.get("degree") != 2):
        return None
    return "s"


def fixed_id(fusion_id: str) -> str:
    """The SolidCraft id that a step gives a line, an arc or a point: the Fusion id with a prefix."""
    return "f_" + _SAFE.sub("_", fusion_id)


def _line(curve: dict, sid: Optional[str]) -> Tuple[str, dict]:
    g = curve["geometry"]
    return "sketch.line", {"points": [xy(g["start"]), xy(g["end"])], "ids": sid, "connect": False}


def _arc(curve: dict, sid: Optional[str]) -> Tuple[str, dict]:
    g = curve["geometry"]
    params = {"center": xy(g["center"]), "start": xy(g["start"]), "end": xy(g["end"]), "id": sid, "connect": False}
    if (g.get("normal") or [0, 0, 1])[2] < 0:
        params["clockwise"] = True
    return "sketch.arc.center_point", params


def _circle(curve: dict, sid: Optional[str]) -> Tuple[str, dict]:
    g = curve["geometry"]
    return "sketch.circle.center", {"center": xy(g["center"]), "radius": cm_to_mm(g["radius"])}


def _ellipse(curve: dict, sid: Optional[str]) -> Tuple[str, dict]:
    g = curve["geometry"]
    c, v = g["center"], g["major_axis"]
    length = math.hypot(v[0], v[1]) or 1.0
    major = [c[0] + v[0] / length * g["major_radius"], c[1] + v[1] / length * g["major_radius"]]
    return "sketch.ellipse", {"center": xy(c), "major": xy(major), "minor_radius": cm_to_mm(g["minor_radius"]), "axes": False}


def _spline(curve: dict, sid: Optional[str]) -> Tuple[str, dict]:
    """A spline, or an elliptical arc as its exact rational B-spline."""
    g = curve["geometry"]
    if norm_type(curve["type"]) == "ellipticalarc":
        points, knots, weights = elliptical_arc(g)
        return "sketch.spline.control_knots", {"points": [xy(p) for p in points], "degree": 2, "knots": knots,
                                               "weights": weights}
    params = {"points": [xy(p) for p in g["control_points"]], "degree": g["degree"], "knots": g["knots"]}
    if g.get("weights"):
        params["weights"] = g["weights"]
    return "sketch.spline.control_knots", params


def _conic(curve: dict, sid: Optional[str]) -> Tuple[str, dict]:
    g = curve["geometry"]
    ends = g["control_points"]
    return "sketch.conic", {"start": xy(ends[0]), "end": xy(ends[-1]), "apex": xy(g["apex"]), "rho": g["rho"]}


_DRAWERS = {"l": _line, "a": _arc, "c": _circle, "e": _ellipse, "s": _spline, "n": _conic}
_END_FIELDS = {"sketch.line": ("points", "points"), "sketch.spline.control_knots": ("points", "points"),
               "sketch.arc.center_point": ("start", "end"), "sketch.conic": ("start", "end")}


def use_point(step: Step, tail: str, point: str) -> None:
    """Make the `start` or `end` of the drawn curve the sketch point `point` that exists already."""
    params, field = step["params"], _END_FIELDS[step["command"]][tail == "end"]
    if field == "points":
        params["points"][-1 if tail == "end" else 0] = point
    else:
        params[field] = point


def draw_step(curve: dict, kind: str, sid: Optional[str], construction: bool) -> Step:
    """The step that draws the curve as a curve of `kind`. `sid` is the id that the curve gets in SolidCraft."""
    command, params = _DRAWERS[kind](curve, sid)
    if construction:
        params["construction"] = True
    return {"command": command, "params": params}


def point_step(point: dict, sid: str) -> Step:
    return {"command": "sketch.point", "params": {"point": xy(point["geometry"]), "id": sid, "connect": False}}


def project_ref(source, body_name: Optional[BodyName] = None) -> Optional[dict]:
    """The sketch.project reference for an edge source, whose projection is one curve. A face or vertex source gives several
    curves or a point, so those curves are drawn and fixed. The body token is not a SolidCraft body name: `body_name` maps it,
    and the reference then names the body, which SolidCraft needs when the edge lies on more than one body."""
    if not isinstance(source, dict) or source.get("kind") != "edge":
        return None
    point = source.get("point")
    if not isinstance(point, (list, tuple)) or len(point) != 3:
        return None
    ref: Dict[str, object] = {source["kind"]: point_mm(list(point))}
    body = body_name(source["body"]) if body_name is not None and source.get("body") else None
    if body is not None:
        ref["body"] = body
    return ref
