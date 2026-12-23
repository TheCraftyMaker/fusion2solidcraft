"""Pipe to solid.pipe.

The record is the add-in's Pipe record, and schema/features/pipe.schema.json gives its form. The picks with the role
`participant` are the target bodies. solid.pipe has a round section and follows the whole path, so another section and a
distance along the path fall back.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from .feature_bodies import feature_bodies
from .path_curves import curve_refs, edge_path
from .primitive_common import size

COMMAND = "solid.pipe"
OPERATIONS = {"NewBody": "new", "Join": "join", "Cut": "cut", "Intersect": "intersect"}


def _required(props: dict, key: str, what: str):
    value = props.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the pipe", COMMAND)
    return value


def _path(ctx: FeatureContext, curves: List[dict]) -> Dict[str, object]:
    kinds = {c.get("kind") for c in curves}
    if kinds == {"edge"}:
        return edge_path(ctx, curves, "path", COMMAND)
    if kinds != {"sketch_curve"}:
        raise NotMapped("the path is not all sketch curves or all edges of one body", COMMAND)
    refs = curve_refs(ctx, curves, "path", COMMAND)
    if len({sketch for sketch, _ in refs}) != 1:
        raise NotMapped("solid.pipe takes a path of one sketch, and this path has several", COMMAND)
    return {"path_sketch": refs[0][0], "path": [curve for _, curve in refs]}


def _whole_path(props: dict) -> bool:
    """Distance one is 1, and distance two is absent or 1. Fusion gives 0 as distance two of a closed path."""
    two = props.get("distance_two")
    full = (1.0, 0.0) if props.get("path_closed") else (1.0,)
    one = _required(props, "distance_one", "distance")["value"]
    return math.isclose(one, 1.0) and (two is None or two["value"] in full)


def map_pipe(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "pipe")
    operation = _required(props, "operation", "operation")
    ensure_named("operation", operation, COMMAND)
    op = OPERATIONS.get(operation)
    if op is None:
        raise NotMapped(f"the operation {operation} has no mapping", "solid.pipe with operation new_component")
    section = _required(props, "section_type", "section type")
    ensure_named("section type", section, COMMAND)
    if section != "Circular":
        raise NotMapped(f"solid.pipe has a round section only, and this pipe has a {section} section", "solid.sweep")
    if not _whole_path(props):
        raise NotMapped("solid.pipe has no distance along the path, and this pipe stops before the end", COMMAND)
    curves = _required(props, "path", "path")
    if not curves:
        raise NotMapped("the add-in recorded no curves for the path", COMMAND)
    params: Dict[str, object] = {"name": ctx.feature["name"]}
    params.update(_path(ctx, curves))
    params["diameter"] = size(ctx, _required(props, "section_size", "section size")["value"])
    if _required(props, "is_hollow", "hollow flag"):
        params["wall"] = size(ctx, _required(props, "section_thickness", "wall thickness")["value"])
    params["operation"] = op
    params.update(feature_bodies(ctx, op))
    return [{"command": COMMAND, "params": params}]


def register(mappers: dict) -> None:
    mappers["Pipe"] = map_pipe
