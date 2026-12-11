"""Geometry of the curves in a bundle sketch record, in cm: points on them, elliptical arcs as B-splines, the
sketch plane, and the spacing and loops that tell how Fusion offset a curve."""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Tuple

from .units import point_mm
from .vectors import dot, sub


def norm_type(name: str) -> str:
    """A Fusion type name in lower case, without separators, the `Sketch` prefix and the `Constraint` or `Dimension`
    suffix: `SketchFittedSpline` gives `fittedspline`."""
    text = name.lower().replace("_", "").replace("-", "").replace(" ", "")
    if text.startswith("sketch"):
        text = text[len("sketch"):]
    if text.endswith("constraint"):
        text = text[: -len("constraint")]
    if text.endswith("dimension"):
        text = text[: -len("dimension")]
    return text


def xy(p) -> List[float]:
    return point_mm(list(p)[:2])


_FULL_TURN_TOL = 1e-6  # rad: a sweep this close to 2 pi is a full ellipse that the recorded angles rounded


def _ellipse_place(g: dict) -> Callable[[float, float], List[float]]:
    """The map from a point (x, y) of the unit circle to the ellipse in cm. The angles run from the major axis,
    counterclockwise about `normal`."""
    cx, cy = g["center"][0], g["center"][1]
    ux, uy = g["major_axis"][0], g["major_axis"][1]
    length = math.hypot(ux, uy) or 1.0
    ux, uy = ux / length, uy / length
    side = -1.0 if (g.get("normal") or [0, 0, 1])[2] < 0 else 1.0
    vx, vy = -uy * side, ux * side
    a, b = g["major_radius"], g["minor_radius"]

    def place(x: float, y: float) -> List[float]:
        return [cx + a * x * ux + b * y * vx, cy + a * x * uy + b * y * vy]

    return place


def _arc_sweep(g: dict) -> Tuple[float, float]:
    """The start angle and the sweep (0 to 2 pi) of an elliptical arc in radians."""
    start = g["start_angle"]
    sweep = g["end_angle"] - start
    if abs(sweep - 2 * math.pi) <= _FULL_TURN_TOL:
        sweep = 2 * math.pi
    elif sweep < 1e-9 or sweep > 2 * math.pi:
        sweep = sweep % (2 * math.pi) or 2 * math.pi
    return start, sweep


def elliptical_arc(g: dict) -> Tuple[List[List[float]], List[float], List[float]]:
    """Control points (cm), knots and weights of an elliptical arc as an exact rational quadratic B-spline.

    The angles run from the major axis, counterclockwise about `normal`. The sweep splits into spans of at most 90 degrees.
    Each span has the circle's quadratic control points on the unit circle, with the middle weight cos(span / 2), and is
    then scaled by the radii and placed on the major and minor axes.
    """
    place = _ellipse_place(g)
    start, sweep = _arc_sweep(g)
    spans = max(1, math.ceil(sweep / (math.pi / 2) - 1e-9))
    step = sweep / spans
    weight = math.cos(step / 2)
    points = [place(math.cos(start), math.sin(start))]
    weights = [1.0]
    for i in range(spans):
        mid = start + (i + 0.5) * step
        end = start + (i + 1) * step
        points.append(place(math.cos(mid) / weight, math.sin(mid) / weight))
        points.append(place(math.cos(end), math.sin(end)))
        weights += [weight, 1.0]
    knots = [0.0] * 3 + [float(k) for i in range(1, spans) for k in (i, i)] + [float(spans)] * 3
    return points, knots, weights


def sketch_plane(sketch: dict) -> dict:
    t = sketch.get("transform") or []
    if len(t) == 16:
        # Matrix3D as a row-major array: the columns are the sketch x axis, y axis and origin.
        return {
            "origin": point_mm([t[3], t[7], t[11]]),
            "x_dir": [t[0], t[4], t[8]],
            "y_dir": [t[1], t[5], t[9]],
        }
    raise ValueError(f"sketch {sketch.get('name')!r} has no 16-number transform")


def side_point(curve: dict, kind: str) -> List[float]:
    """A point on the curve, to tell sketch.offset which side to offset to."""
    g = curve["geometry"]
    if kind == "l":
        a, b = g["start"], g["end"]
        return xy([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])
    if kind == "c":
        c = g["center"]
        return xy([c[0] + g["radius"], c[1]])
    if kind == "a":
        c, s, e = g["center"], g["start"], g["end"]
        a0 = math.atan2(s[1] - c[1], s[0] - c[0])
        a1 = math.atan2(e[1] - c[1], e[0] - c[0])
        clockwise = (g.get("normal") or [0, 0, 1])[2] < 0
        sweep = (a0 - a1) % (2 * math.pi) if clockwise else (a1 - a0) % (2 * math.pi)
        mid = a0 + (-sweep if clockwise else sweep) / 2
        r = math.hypot(s[0] - c[0], s[1] - c[1])
        return xy([c[0] + r * math.cos(mid), c[1] + r * math.sin(mid)])
    if kind == "e":
        return xy(_ellipse_place(g)(1.0, 0.0))
    if norm_type(curve["type"]) == "ellipticalarc":
        start, sweep = _arc_sweep(g)
        mid = start + sweep / 2
        return xy(_ellipse_place(g)(math.cos(mid), math.sin(mid)))
    pts = g.get("fit_points") or g.get("control_points") or [g.get("center", [0, 0])]
    return xy(pts[len(pts) // 2])


TOL = 1e-3  # cm: the spacing and extent tolerance of the offset geometry checks


def spacing(parent: dict, child: dict) -> Optional[float]:
    """The recorded distance from a parent curve to its offset child in cm, or None when the pair is not a pair of parallel
    lines or concentric circles or arcs, which are the only ones that this check can measure."""
    pk, ck = norm_type(parent["type"]), norm_type(child["type"])
    pg, cg = parent["geometry"], child["geometry"]
    if pk == ck == "line":
        d = sub(pg["end"], pg["start"])
        n2 = dot(d, d)
        if n2 == 0:
            return None
        e = sub(cg["end"], cg["start"])
        if abs(dot(d, e)) < (1 - 1e-6) * math.sqrt(n2 * dot(e, e) or 1.0):
            return None  # not parallel
        w = sub(cg["start"], pg["start"])
        k = dot(w, d) / n2
        return math.sqrt(max(dot(w, w) - k * k * n2, 0.0))
    if pk == ck and pk in ("circle", "arc") and "radius" in pg and "radius" in cg:
        if math.dist(pg["center"], cg["center"]) > TOL:
            return None
        return abs(pg["radius"] - cg["radius"])
    return None


def same_extent(parent: dict, child: dict) -> bool:
    """False when the child is a line whose ends lie elsewhere along the parent's direction: Fusion trimmed it, and
    sketch.offset would keep the parent's extent."""
    if norm_type(parent["type"]) != "line" or norm_type(child["type"]) != "line":
        return True
    pg, cg = parent["geometry"], child["geometry"]
    d = sub(pg["end"], pg["start"])
    length = math.sqrt(dot(d, d))
    if length == 0:
        return True
    u = [x / length for x in d]
    a = dot(sub(cg["start"], pg["start"]), u)
    b = dot(sub(cg["end"], pg["start"]), u)
    return (abs(a) < TOL and abs(b - length) < TOL) or (abs(b) < TOL and abs(a - length) < TOL)


def _ends(curve: dict) -> Optional[List[list]]:
    """The end points of a curve in cm: none for a curve that closes on itself, and None when they are not known."""
    kind = norm_type(curve["type"])
    g = curve["geometry"]
    if kind in ("circle", "ellipse"):
        return []
    if "start" in g and "end" in g:
        ends = [g["start"], g["end"]]
    elif g.get("control_points"):
        ends = [g["control_points"][0], g["control_points"][-1]]
    else:
        return None
    return [] if math.dist(ends[0], ends[1]) < TOL else ends


def closed_loop(curves: List[dict]) -> bool:
    """True when the curves close up on their own: each end of each one meets an end of another one."""
    points = []
    for i, curve in enumerate(curves):
        ends = _ends(curve)
        if ends is None:
            return False
        points += [(i, e) for e in ends]
    return all(any(j != i and math.dist(p, q) < TOL for j, q in points) for i, p in points)
