"""Whether the edge that a projected sketch curve came from is in SolidCraft and has the ends of the recorded curve."""

from __future__ import annotations

import copy
import math
from typing import List

from .context import FeatureContext
from .curve_match import curve_ends
from .picks import sketch_point_mm
from .sketch_geometry import xy
from .topology import POINT_TOL_MM, edges_at
from .units import point_mm


def source_resolves(ctx: FeatureContext, source: dict, curve: dict, transform: List[float]) -> bool:
    """True when an edge of the source body lies at the source point and, for a curve with two ends, the edge seen in
    the sketch ends where the curve ends."""
    token = source.get("body")
    point = source.get("point")
    if not token or not ctx.bodies.has(token) or not isinstance(point, list) or len(point) != 3:
        return False
    edges = edges_at(ctx, ctx.bodies.sc_name(token), point_mm(point))
    ends = curve_ends(curve)
    if not ends:
        return bool(edges)
    want = [xy(e) for e in ends]  # the record's curves are in sketch space already
    for edge in edges:
        got = [sketch_point_mm(transform, [v / 10.0 for v in edge[k]]) for k in ("start", "end")]
        if any(all(math.dist(w, g) <= POINT_TOL_MM for w, g in zip(want, order)) for order in (got, got[::-1])):
            return True
    return False


def resolved_sketch(state, item) -> dict:
    """A copy of the sketch record in which each curve projected from an edge that SolidCraft cannot find, or whose
    SolidCraft edge has other ends than the curve, is a reference curve."""
    sketch = copy.deepcopy(state.bundle.sketch(item.index))
    ctx = state.context(item.index, {})
    for curve in sketch["curves"]:
        source = curve.get("projected_from")
        if isinstance(source, dict) and source.get("kind") == "edge" and not source_resolves(ctx, source, curve, sketch["transform"]):
            curve["projected_from"] = None
            curve["reference"] = True
    return sketch
