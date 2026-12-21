"""Mapper for Chamfer.

The record is the add-in's, pinned by `chamfer_properties` in schema/features/chamfer.schema.json. A chamfer has edge sets,
and each set has one type: equal distance, two distances, or a distance and an angle. Each set becomes one solid.chamfer.
Fusion cuts all sets in one step and SolidCraft cuts them one after the other, so sets that share a vertex can give a
different corner than Fusion. The check of the result after the step is the only guard for that case.

A second distance and an angle go to the face that SolidCraft calls first: the one that faces up most. Fusion's
`isFlipped` swaps the two distances, so it becomes `flip`.

Options with no mapping, and so a fallback: a corner type other than "Chamfer" (miter, blend: U10 in tasks/upstream-drafts.md),
an edge set type that this module does not know, and a set with a missing value.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..context import FeatureContext, NotMapped
from ..picks import resolve_edge
from .face_ops import _one_body, _props

SUGGESTION = "solid.chamfer"
EQUAL = "EqualDistanceChamferEdgeSet"
TWO_DISTANCES = "TwoDistancesChamferEdgeSet"
DISTANCE_AND_ANGLE = "DistanceAndAngleChamferEdgeSet"


def _edge_groups(ctx: FeatureContext) -> Dict[int, List[dict]]:
    """The edge picks by edge set. The add-in gives the picks of set N the role `edges.N`."""
    groups: Dict[int, List[dict]] = {}
    for pick in ctx.feature.get("picks", []):
        head, _, tail = pick.get("role", "").partition(".")
        if pick.get("kind") != "edge" or head != "edges" or not tail.isdigit():
            raise NotMapped(f"the chamfer has a pick that is not an edge of an edge set ({pick.get('kind')} "
                            f"{pick.get('role')!r})", SUGGESTION)
        groups.setdefault(int(tail), []).append(pick)
    return groups


def _corner(props: dict) -> None:
    corner = props.get("corner_type")
    if corner is None:
        raise NotMapped("Fusion did not give the corner type of the chamfer", SUGGESTION)
    if corner in ("Miter", "Blend"):
        raise NotMapped(f"a chamfer with a {corner.lower()} corner has no mapping", SUGGESTION)
    if corner != "Chamfer":
        raise NotMapped(f"the corner type {corner} of the chamfer has no mapping", SUGGESTION)


def _angle(ctx: FeatureContext, value: dict) -> str:
    text = (value.get("expression") or "").strip()
    if text:
        return ctx.params.convert(text)
    if "value" not in value:
        raise NotMapped("Fusion gave no value for the angle of an edge set", SUGGESTION)
    return f"{round(math.degrees(value['value']), 9):g} deg"


def _set_params(ctx: FeatureContext, edge_set: dict) -> dict:
    """The distance fields of one edge set, with the chain flag."""
    kind = edge_set.get("type")
    if kind not in (EQUAL, TWO_DISTANCES, DISTANCE_AND_ANGLE):
        raise NotMapped(f"the edge set {kind} has no mapping", SUGGESTION)
    if edge_set.get("distance") is None:
        raise NotMapped("Fusion did not give the distance of an edge set", SUGGESTION)
    chain = edge_set.get("is_tangent_chain")
    if not isinstance(chain, bool):
        raise NotMapped("Fusion did not give the tangent chain flag of an edge set", SUGGESTION)
    params = {"distance": ctx.length(None, edge_set["distance"]), "tangent_chain": chain}
    if kind == EQUAL:
        return params
    if kind == TWO_DISTANCES:
        if edge_set.get("distance_two") is None:
            raise NotMapped("Fusion did not give the second distance of an edge set", SUGGESTION)
        params["distance2"] = ctx.length(None, edge_set["distance_two"])
    else:
        if edge_set.get("angle") is None:
            raise NotMapped("Fusion did not give the angle of an edge set", SUGGESTION)
        params["angle"] = _angle(ctx, edge_set["angle"])
    flipped = edge_set.get("is_flipped")
    if not isinstance(flipped, bool):
        raise NotMapped("Fusion did not give the flip flag of an edge set", SUGGESTION)
    if flipped:
        params["flip"] = True
    return params


def map_chamfer(ctx: FeatureContext) -> List[dict]:
    props = _props(ctx, "chamfer")
    _corner(props)
    sets = props.get("edge_sets") or []
    if not sets:
        raise NotMapped("the chamfer records no edge set", SUGGESTION)
    set_params = [_set_params(ctx, edge_set) for edge_set in sets]
    groups = _edge_groups(ctx)
    if not groups:
        raise NotMapped("the chamfer records no edges", SUGGESTION)
    if sorted(groups) != list(range(len(sets))):
        raise NotMapped(f"the chamfer has {len(sets)} edge sets but picks for the sets {sorted(groups)}", SUGGESTION)
    body = _one_body(ctx, [p for n in sorted(groups) for p in groups[n]], SUGGESTION)

    name = ctx.feature["name"]
    steps = []
    for n, params in enumerate(set_params):
        step_name = name if len(sets) == 1 else f"{name} set {n + 1}"
        edges = [resolve_edge(ctx, pick) for pick in groups[n]]
        steps.append({"command": SUGGESTION, "params": {"name": step_name, "body": body, "edges": edges, **params}})
    return steps


def register(mappers: dict) -> None:
    mappers["Chamfer"] = map_chamfer
