"""Mapper for Chamfer.

The record is the add-in's, pinned by `chamfer_properties` in schema/features/chamfer.schema.json. A chamfer has edge sets,
and each set has one type: equal distance, two distances, or a distance and an angle. Each set becomes one solid.chamfer.
Fusion cuts all sets in one step and SolidCraft cuts them one after the other, so sets that share a vertex can give a
different corner than Fusion. The check of the result after the step is the only guard for that case.

SolidCraft puts `distance` on the face that faces up most, and `distance2` or the angle on the other. Fusion chooses its
first face in another way on some edges, so `isFlipped` alone does not give the orientation. A set with two different
values is therefore tried: the mapper runs the steps with each flip setting, compares the shape with Fusion's result STEP
and keeps the setting that matches. The recorded flip is tried first. No setting that matches gives a fallback.

Options with no mapping, and so a fallback: a corner type other than "Chamfer" (miter, blend: U10 in tasks/upstream-drafts.md),
an edge set type that this module does not know, and a set with a missing value.
"""

from __future__ import annotations

import copy
import itertools
import math
from typing import Dict, List, Optional

from ..context import FeatureContext, NotMapped, sc_component
from ..mcp_client import McpError, McpServerExited, McpTimeout
from ..picks import resolve_edge
from ..session import StepFailed
from ..shape import TOLERANCE_MM, Undecided, deviation
from .face_ops import one_body, props_of

SUGGESTION = "solid.chamfer"
EQUAL = "EqualDistanceChamferEdgeSet"
TWO_DISTANCES = "TwoDistancesChamferEdgeSet"
DISTANCE_AND_ANGLE = "DistanceAndAngleChamferEdgeSet"
PROBE = "chamfer-orientation"
MOST_PROBED_SETS = 4
_FATAL = (McpServerExited, McpTimeout)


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


def _gives_fusions_shape(ctx: FeatureContext, steps: List[dict], data: bytes, component) -> Optional[bool]:
    """Runs the steps, compares the chamfered body with Fusion's result and undoes all of it. None when SolidCraft refuses
    a step. A stopped or hung server is not asked to restore."""
    session = ctx.session
    session.checkpoint(PROBE)
    try:
        session.batch(steps)
        created = session.insert_step(data, sc_component(session, component))
        body = steps[0]["params"]["body"]
        matches = any(deviation(session, body, name).max_mm <= TOLERANCE_MM for name in created)
    except _FATAL:
        raise
    except StepFailed:
        matches = None
    except (McpError, Undecided):
        matches = False
    session.restore(PROBE)
    return matches


def _oriented(ctx: FeatureContext, steps: List[dict], unequal: List[int]) -> List[dict]:
    """The steps with the flip of each step in `unequal` set so that the body matches Fusion's result."""
    data = ctx.bundle.result_step(ctx.index)
    expected = ctx.bundle.result(ctx.index)
    if data is None or not expected or not expected.get("bodies"):
        raise NotMapped("the bundle has no Fusion result to decide the orientation of the chamfer", SUGGESTION)
    if len(unequal) > MOST_PROBED_SETS:
        raise NotMapped(f"the chamfer has {len(unequal)} edge sets with unequal values, too many to orient", SUGGESTION)
    refused = True
    for toggles in itertools.product((False, True), repeat=len(unequal)):
        trial = copy.deepcopy(steps)
        for index, toggle in zip(unequal, toggles):
            if toggle:
                params = trial[index]["params"]
                params["flip"] = not params.pop("flip", False)
                if not params["flip"]:
                    del params["flip"]
        matches = _gives_fusions_shape(ctx, trial, data, expected["bodies"][0].get("component"))
        if matches:
            ctx.shape_proven = True
            return trial
        refused = refused and matches is None
    if refused:
        return steps
    raise NotMapped("no flip setting of the chamfer gives the shape of Fusion's result", SUGGESTION)


def map_chamfer(ctx: FeatureContext) -> List[dict]:
    props = props_of(ctx, "chamfer")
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
    body = one_body(ctx, [p for n in sorted(groups) for p in groups[n]], SUGGESTION)

    name = ctx.feature["name"]
    steps = []
    for n, params in enumerate(set_params):
        step_name = name if len(sets) == 1 else f"{name} set {n + 1}"
        edges = [resolve_edge(ctx, pick) for pick in groups[n]]
        steps.append({"command": SUGGESTION, "params": {"name": step_name, "body": body, "edges": edges, **params}})
    unequal = [n for n, edge_set in enumerate(sets) if edge_set["type"] != EQUAL]
    return _oriented(ctx, steps, unequal) if unequal else steps


def register(mappers: dict) -> None:
    mappers["Chamfer"] = map_chamfer
