"""Pattern on Path as solid.pattern.path. The path is a chain of sketch curves of one sketch or of edges of one body. The
instances have no simple positions to prove, so the result check against Fusion is the check of this pattern."""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..picks import resolve_edge
from .pattern_input import (count_text, elements_of, input_params, length_text, props, quantity_value, skipped_instances,
                            step)
from .pattern_layout import clean

COMMAND = "solid.pattern.path"


def _path_params(ctx: FeatureContext, curves: List[dict]) -> Dict[str, object]:
    kinds = {c.get("kind") for c in curves}
    if kinds == {"sketch_curve"}:
        if len({c["sketch_index"] for c in curves}) != 1:
            raise NotMapped("the path curves are in more than one sketch", COMMAND)
        refs = []
        for c in curves:
            ref = ctx.sketch_ref(c["sketch_index"], c["curve_id"])
            if ref is None:
                raise NotMapped(f"the path curve {c['curve_id']} of sketch {c['sketch_index']} did not build in SolidCraft or "
                                "has no known curve id", COMMAND)
            refs.append(ref)
        return {"path_sketch": refs[0][0], "path": [r[1] for r in refs]}
    if kinds == {"edge"}:
        if len({c.get("body_token") for c in curves}) != 1:
            raise NotMapped("the path edges belong to more than one body", COMMAND)
        points = [resolve_edge(ctx, c) for c in curves]
        return {"path_body": ctx.bodies.sc_name(curves[0]["body_token"]), "path_edges": points}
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
    count = int(round(quantity_value(quantity)))
    if count != len(elements):
        raise NotMapped(f"the pattern has quantity {count} but {len(elements)} elements", COMMAND)
    kind = p.get("distance_type")
    ensure_named("distance type", kind, COMMAND)
    if kind not in ("Spacing", "Extent"):
        raise NotMapped(f"the distance type {kind} has no mapping", COMMAND)
    options = _path_params(ctx, curves)
    options["count"] = count_text(ctx, quantity, count, False)
    options["spacing" if kind == "Spacing" else "distance"] = length_text(ctx, p.get("distance"), "distance")
    if p.get("start_point"):
        options["start_fraction"] = clean(p["start_point"])
    if p.get("flip"):
        options["flip"] = True
    if p.get("along_path"):
        options["orientation"] = "path"
    skipped = skipped_instances(elements, range(1, count + 1), False)
    if skipped:
        options["skip"] = skipped
    return step(ctx, COMMAND, copied, options, count)
