"""Pattern on Path as solid.pattern.path. The path is a chain of sketch curves of one sketch or of edges of one body. The
instances have no simple positions to prove, so the result check against Fusion is the check of this pattern: with a start
point inside the path, or a turn along a curved path, Fusion can put the copies where SolidCraft does not."""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from .path_curves import curve_refs, edge_path
from .pattern_input import (count_text, elements_of, input_params, instance_count, length_text, props, skipped_instances,
                            step, value_mm)
from .pattern_layout import TOL_MM, clean, close

COMMAND = "solid.pattern.path"


def _path_params(ctx: FeatureContext, curves: List[dict]) -> Dict[str, object]:
    kinds = {c.get("kind") for c in curves}
    if kinds == {"sketch_curve"}:
        if len({c["sketch_index"] for c in curves}) != 1:
            raise NotMapped("the path curves are in more than one sketch", COMMAND)
        refs = curve_refs(ctx, curves, "path", COMMAND)
        return {"path_sketch": refs[0][0], "path": [r[1] for r in refs]}
    if kinds == {"edge"}:
        return edge_path(ctx, curves, "path", COMMAND)
    raise NotMapped("the path is not all sketch curves or all edges of one body", COMMAND)


def map_path(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "pattern on path")
    p = props(ctx)
    copied = input_params(ctx, COMMAND)
    if p.get("symmetric"):
        raise NotMapped("SolidCraft has no symmetric pattern on a path", COMMAND)
    curves = p.get("path")
    if not isinstance(curves, list) or not curves:
        raise NotMapped("the add-in recorded no curves for the path", COMMAND)
    elements = elements_of(p)
    quantity = p.get("quantity")
    count = instance_count(quantity, elements)
    kind = p.get("distance_type")
    ensure_named("distance type", kind, COMMAND)
    if kind not in ("Spacing", "Extent"):
        raise NotMapped(f"the distance type {kind} has no mapping", COMMAND)
    if close(value_mm(p.get("distance"), "distance"), 0.0, TOL_MM):
        raise NotMapped("SolidCraft has no pattern on a path with a distance of 0", COMMAND)
    options = _path_params(ctx, curves)
    options["count"] = count_text(ctx, quantity, count)
    options["spacing" if kind == "Spacing" else "distance"] = length_text(ctx, p.get("distance"), "distance")
    start = p.get("start_point") or 0.0
    if p.get("flip"):
        start = 1.0 - start  # SolidCraft counts the fraction along the flipped path
    if clean(start):
        options["start_fraction"] = clean(start)
    if p.get("flip"):
        options["flip"] = True
    if p.get("along_path"):
        options["orientation"] = "path"
    skipped = skipped_instances(elements, range(1, count + 1), False)
    if skipped:
        options["skip"] = skipped
    return step(ctx, COMMAND, copied, options, count)
