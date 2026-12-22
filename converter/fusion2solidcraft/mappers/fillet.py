"""Mapper for Fillet. Face, edge and pick handling is shared with face_ops.py.

The record is the add-in's, pinned by `fillet_properties` in schema/features/fillet.schema.json. Each edge set has a kind:
constant radius, chord length, variable radius or asymmetric. A fillet with no mapping falls back: a full round, a rule
fillet, a G2 fillet, a variable fillet with mid radii, a fillet of several edges with a setback corner (the API gives no
setback distances), and several edge sets of which one is not constant-radius.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from ..context import FeatureContext, NotMapped
from ..orientation import oriented
from ..picks import resolve_edge
from ..units import cm_to_mm
from .face_ops import flag, one_body, props_of

CONSTANT_SET = "ConstantRadiusFilletEdgeSet"
ASYMMETRIC_SET = "AsymmetricFilletEdgeSet"
# The add-in names Fusion's filletFeatureType. "Standard" is a plain fillet. Bundles of an older add-in wrote a plain
# fillet as "Rule" (the number 0 under a wrong name) and the rule fillet as "Constant".
PLAIN_FILLETS = ("Standard", "Rule", "Constant")


def _edge_groups(ctx: FeatureContext) -> Dict[int, List[dict]]:
    """The edge picks by edge set. The add-in gives the picks of set N the role `edges.N`."""
    groups: Dict[int, List[dict]] = {}
    for pick in ctx.feature.get("picks", []):
        role = pick.get("role", "")
        head, _, tail = role.partition(".")
        if pick.get("kind") != "edge" or head != "edges" or not tail.isdigit():
            raise NotMapped(f"the fillet has a pick that is not an edge of an edge set ({pick.get('kind')} {role!r})",
                            "solid.fillet")
        groups.setdefault(int(tail), []).append(pick)
    return groups


def _fillet_options(props: dict, picks: List[dict]) -> None:
    kind = props.get("fillet_feature_type")
    if kind is None:
        raise NotMapped("Fusion did not give the fillet type", "solid.fillet")
    if kind == "FullRound":
        raise NotMapped("a full round fillet has no mapping", "solid.fillet with a large radius")
    if kind == "RuleFillet":
        raise NotMapped("a rule fillet has no mapping", "solid.fillet")
    if kind not in PLAIN_FILLETS:
        raise NotMapped(f"the fillet type {kind} has no mapping", "solid.fillet")
    # The corner type matters only where filleted edges meet: a fillet of one edge has no corner.
    one_edge = sum(1 for p in picks if p.get("kind") == "edge") == 1
    if not flag(props, "is_rolling_ball_corner", "corner type of the fillet", "solid.fillet") and not one_edge:
        raise NotMapped("a fillet with a setback corner has no mapping: Fusion's API gives no setback distances",
                        "solid.fillet with setbacks")


def _set_continuity(props: dict, edge_set: dict) -> str:
    """"Tangent", the only continuity that has a mapping. SolidCraft's curvature section is not Fusion's G2 shape: on a
    box edge the volume differs by 0.19 % and the surfaces by 0.12 mm."""
    value = edge_set.get("continuity") or "Tangent"
    if value == "Connected":
        raise NotMapped("a fillet with connected (G0) continuity has no mapping", "solid.fillet")
    if value == "Curvature" or flag(props, "is_g2", "G2 flag of the fillet", "solid.fillet"):
        raise NotMapped("a G2 fillet has no mapping: SolidCraft's curvature section differs from Fusion's "
                        "(continuity Curvature)", "solid.fillet with type curvature")
    return value


def _required(edge_set: dict, key: str, what: str, suggestion: str) -> dict:
    value = edge_set.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of an edge set", suggestion)
    return value


def _single_set_params(ctx: FeatureContext, props: dict, edge_set: dict, kind: str) -> dict:
    """The type and radius fields of a fillet with one edge set of a kind other than constant radius. The parameter
    role of a value is known only because the feature has one set."""
    suggestion = "solid.fillet"
    if kind == "ChordLengthFilletEdgeSet":
        if _set_continuity(props, edge_set) != "Tangent":
            raise NotMapped("a chord length fillet with curvature continuity has no mapping", suggestion)
        chord = _required(edge_set, "chord_length", "chord length", suggestion)
        return {"type": "chord", "radius": ctx.length("ChordLen", chord)}
    if kind == "VariableRadiusFilletEdgeSet":
        if _set_continuity(props, edge_set) != "Tangent":
            raise NotMapped("a variable fillet with curvature continuity has no mapping", suggestion)
        first = _required(edge_set, "start_radius", "start radius", suggestion)
        last = _required(edge_set, "end_radius", "end radius", suggestion)
        params = {"type": "variable", "radius": ctx.length("StartRadius", first),
                  "radius2": ctx.length("EndRadius", last)}
        if edge_set.get("mid_points"):
            # pylint: disable-next=raising-format-tuple
            raise NotMapped("a variable fillet with mid radii has no mapping: SolidCraft's curve between the radii differs "
                            "from Fusion's (0.1 % of the volume on a box edge)", suggestion)
        if first.get("value") != last.get("value"):
            start = edge_set.get("start_point_cm")
            if start is None:
                raise NotMapped("Fusion did not give the start vertex of the variable fillet: the start radius cannot be "
                                "placed", suggestion)
            params["start"] = [cm_to_mm(v) for v in start]
        return params
    if kind == "AsymmetricFilletEdgeSet":
        flipped = edge_set.get("is_flipped")
        if not isinstance(flipped, bool):
            raise NotMapped("Fusion did not give the flip flag of the asymmetric fillet", suggestion)
        one = _required(edge_set, "offset_one", "first distance", suggestion)
        two = _required(edge_set, "offset_two", "second distance", suggestion)
        return {"type": "two_distance", "distance": ctx.length("EdgeOffset1", one),
                "distance2": ctx.length("EdgeOffset2", two), "flip": flipped}
    raise NotMapped(f"the edge set {kind} has no mapping", suggestion)


def _swapped(params: dict) -> Optional[dict]:
    """The step with its two distances or end radii the other way round, or None when the order does not matter."""
    if params.get("type") == "two_distance":
        return dict(params, flip=not params["flip"])
    if params.get("type") == "variable" and params["radius"] != params["radius2"]:
        return dict(params, radius=params["radius2"], radius2=params["radius"])
    return None


def map_fillet(ctx: FeatureContext) -> List[dict]:
    """One solid.fillet for all edge sets: Fusion blends the sets together, and `edge_radii` gives each edge the radius of
    its set. Several sets are mapped only when every set has a constant radius and the same continuity. A chord length,
    variable or asymmetric set is mapped alone, because `edge_radii` carries constant radii only."""
    suggestion = "solid.fillet"
    props = props_of(ctx, "fillet")
    _fillet_options(props, ctx.feature.get("picks", []))
    chain = flag(props, "is_tangent_chain", "tangent chain flag of the fillet", suggestion)
    sets = props.get("edge_sets") or []
    if not sets:
        raise NotMapped("the fillet records no edge set", suggestion)
    kinds = {edge_set.get("type") for edge_set in sets}
    if len(sets) > 1 and kinds != {CONSTANT_SET}:
        raise NotMapped("a fillet with more than one edge set is mapped only when every set has a constant radius "
                        "(chord length, variable and asymmetric sets are not blended)", suggestion)
    # Fusion gives an asymmetric fillet curvature continuity and the G2 flag: that is its normal shape.
    continuity = {_set_continuity(props, edge_set) for edge_set in sets if edge_set.get("type") != ASYMMETRIC_SET}
    if len(continuity) > 1:
        raise NotMapped("the edge sets have different continuity", suggestion)
    groups = _edge_groups(ctx)
    if not groups:
        raise NotMapped("the fillet records no edges", suggestion)
    if sorted(groups) != list(range(len(sets))):
        raise NotMapped(f"the fillet has {len(sets)} edge sets but picks for the sets {sorted(groups)}", suggestion)
    picks = [p for n in sorted(groups) for p in groups[n]]
    points = {n: [resolve_edge(ctx, p) for p in group] for n, group in groups.items()}
    body = one_body(ctx, picks, suggestion)
    params = {"name": ctx.feature["name"], "body": body, "edges": [pt for n in sorted(groups) for pt in points[n]],
              "tangent_chain": chain}

    if kinds != {CONSTANT_SET}:
        params.update(_single_set_params(ctx, props, sets[0], sets[0].get("type")))
        step = {"command": suggestion, "params": params}
        swapped = _swapped(params)
        return [step if swapped is None else oriented(ctx, step, swapped)]
    for edge_set in sets:
        if edge_set.get("radius") is None:
            raise NotMapped("Fusion did not give the radius of an edge set", suggestion)
    # The model parameter of a radius is known by its role only when the feature has one set.
    radii = [ctx.length("Radius" if len(sets) == 1 else None, edge_set["radius"]) for edge_set in sets]
    params.update({"radius": radii[0], "type": "constant"})
    if len(sets) > 1:
        # SolidCraft takes edge_radii only for the picked edges alone, so the chain is not grown. An edge that Fusion
        # added to the chain and the add-in did not record stays sharp, and only the check after the step can show it.
        params["edge_radii"] = [radii[n] for n in sorted(groups) for _ in groups[n]]
        params["tangent_chain"] = False
    return [{"command": suggestion, "params": params}]


def register(mappers: dict) -> None:
    mappers["Fillet"] = map_fillet
