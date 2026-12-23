"""Split Body with a sketch curve as the splitting tool: the chain of joined curves that Fusion cuts with, and the
plane of a single straight line."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

from ..context import FeatureContext, NotMapped
from ..units import point_mm
from ..vectors import cross, dot

PARALLEL_TOL = 1e-9
JOIN_TOL_CM = 1e-6
Step = Tuple[str, Dict[str, Any]]


def unit(v: Sequence[float]) -> List[float]:
    """`v` scaled to length 1. A zero vector raises ZeroDivisionError, so its feature falls back."""
    n = math.sqrt(dot(v, v))
    return [x / n for x in v]


def clean(v: float) -> float:
    return round(v, 9) + 0.0


def _is_line(ctx: FeatureContext, pick: dict) -> bool:
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    curve = next((c for c in sketch["curves"] if c["id"] == pick["curve_id"]), None)
    return curve is not None and curve.get("type") == "SketchLine"


def _line_plane(ctx: FeatureContext, pick: dict) -> dict:
    """The plane through a straight sketch line along the sketch normal, in mm."""
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    curve = next((c for c in sketch["curves"] if c["id"] == pick["curve_id"]), None)
    if curve is None or curve.get("type") != "SketchLine":
        raise NotMapped(f"the splitting tool is the sketch curve {pick['curve_id']}, which is not a straight line",
                        "solid.split_body with sketch and line")
    t = sketch["transform"]
    rows = [[t[0], t[1], t[2]], [t[4], t[5], t[6]], [t[8], t[9], t[10]]]

    def to_world(v):
        return [dot(row, v) for row in rows]

    g = curve["geometry"]
    direction = to_world([e - s for s, e in zip(g["start"], g["end"])])
    normal = cross(direction, to_world([0.0, 0.0, 1.0]))
    if dot(normal, normal) < PARALLEL_TOL:
        raise NotMapped("the splitting line has no direction in its sketch plane", "solid.split_body")
    return {"origin": point_mm(pick["point"]), "normal": [clean(c) for c in unit(normal)]}


def _ends(curve: dict) -> List[List[float]]:
    """The two ends of a sketch curve in sketch space, or no points for a closed curve or a text."""
    g = curve.get("geometry", {})
    if "start" in g and "end" in g:
        return [g["start"], g["end"]]
    points = g.get("control_points")
    return [points[0], points[-1]] if points and not (g.get("periodic") or g.get("closed")) else []


def _chain(ctx: FeatureContext, pick: dict) -> List[str]:
    """The ids of the curves that Fusion cuts with, in joined order. Fusion follows the picked curve through each end
    that exactly one other curve shares. Construction curves count, projected curves do not."""
    drawn = {c["id"]: _ends(c) for c in ctx.bundle.sketch(pick["sketch_index"])["curves"] if not c.get("reference")}
    chain = [pick["curve_id"]]
    for forward in (True, False):
        side = 1 if forward else 0
        curve, ends = pick["curve_id"], drawn.get(pick["curve_id"])
        while ends:
            at = ends[side]
            joined = [(i, e) for i, e in drawn.items() if i != curve and any(math.dist(at, x) <= JOIN_TOL_CM for x in e)]
            if len(joined) != 1 or joined[0][0] in chain:
                break
            curve, ends = joined[0]
            # The walk goes on from the end that is not the one it came in by.
            side = 1 if math.dist(at, ends[0]) <= JOIN_TOL_CM else 0
            chain.insert(len(chain) if forward else 0, curve)
    return chain


def split_by_curve(ctx: FeatureContext, tool: dict, targets: List[str], extended: bool) -> List[Step]:
    """A curve that is not extended cuts only as far as it is drawn, and joined curves cut as one chain, so only a
    straight line on its own with an extended tool becomes its plane."""
    chain = _chain(ctx, tool)
    if extended and len(chain) == 1 and _is_line(ctx, tool):
        plane = _line_plane(ctx, tool)
        return [("solid.split_body", {"body": target, "plane": plane}) for target in targets]
    refs = [ctx.sketch_ref(tool["sketch_index"], curve) for curve in chain]
    if None in refs:
        raise NotMapped(f"the splitting tool is the curve {tool['curve_id']} of sketch {tool['sketch_index']}, which "
                        "did not build in SolidCraft or has no known curve id", "solid.split_body with sketch and line")
    cut = {"line": refs[0][1]} if len(refs) == 1 else {"curves": [curve for _, curve in refs]}
    if not extended:
        cut["extend"] = False
    return [("solid.split_body", {"body": target, "sketch": refs[0][0], **cut}) for target in targets]
