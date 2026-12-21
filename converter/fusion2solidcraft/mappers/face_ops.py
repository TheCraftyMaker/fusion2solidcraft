"""Mappers for Offset Faces, Delete Face, Fillet and Shell.

The records are the add-in's, pinned by `fillet_properties`, `shell_properties`, `offset_faces_properties` and
`delete_face_properties` in schema/features/delete_face.schema.json. Faces and edges are picks with a world point. Each point goes
through resolve_face or resolve_edge, which check the face or edge that SolidCraft snaps it to. All picks of one
feature must lie on one body. A property that Fusion did not give (null) or an option with no SolidCraft command makes
the feature fall back.

Options with no mapping, and so a fallback: a full round fillet, a rule fillet, a fillet with a setback corner (the API
gives no setback distances), several edge sets of which one is not constant-radius, a shell with rounded corners and a
shell whose inside and outside thicknesses differ.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..context import FeatureContext, NotMapped
from ..picks import resolve_body, resolve_edge, resolve_face
from ..units import cm_to_mm

CONSTANT_SET = "ConstantRadiusFilletEdgeSet"
# The add-in names Fusion's filletFeatureType. "Standard" is a plain fillet. Bundles of an older add-in wrote a plain
# fillet as "Rule" (the number 0 under a wrong name) and the rule fillet as "Constant".
PLAIN_FILLETS = ("Standard", "Rule", "Constant")
THICKNESS_EPS = 1e-12


def _props(ctx: FeatureContext, what: str) -> dict:
    props = ctx.feature.get("properties", {})
    if props.get("unreadable_picks"):
        raise NotMapped(f"the add-in could not read every pick of the {what}", None)
    return props


def _flag(props: dict, key: str, what: str, suggestion: str) -> bool:
    value = props.get(key)
    if not isinstance(value, bool):
        raise NotMapped(f"Fusion did not give the {what}", suggestion)
    return value


def _one_body(ctx: FeatureContext, picks: List[dict], suggestion: str) -> str:
    names = {ctx.bodies.sc_name(p["body_token"]) for p in picks}
    if len(names) != 1:
        raise NotMapped("the picks lie on more than one body", suggestion)
    return names.pop()


def _face_picks(ctx: FeatureContext, role: str, what: str, suggestion: str) -> List[dict]:
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == role]
    if not picks:
        raise NotMapped(f"the {what} records no face", suggestion)
    if any(p.get("kind") != "face" for p in picks):
        raise NotMapped(f"the {what} picks something other than faces", suggestion)
    return picks


def _faces(ctx: FeatureContext, role: str, what: str, suggestion: str) -> Tuple[str, List[List[float]]]:
    picks = _face_picks(ctx, role, what, suggestion)
    points = [resolve_face(ctx, p) for p in picks]
    return _one_body(ctx, picks, suggestion), points


def map_offset_faces(ctx: FeatureContext) -> List[dict]:
    suggestion = "solid.offset_face"
    props = _props(ctx, "offset faces feature")
    body, faces = _faces(ctx, "faces", "offset faces feature", suggestion)
    distance = ctx.length("distance", props.get("distance"))
    return [{"command": suggestion, "params": {"name": ctx.feature["name"], "body": body, "faces": faces,
                                               "distance": distance}}]


def map_delete_face(ctx: FeatureContext) -> List[dict]:
    """Fusion closes the gap of a deleted face with the faces around it, so the step heals. It does not grow the pick:
    a pick that cannot heal alone is refused and the feature falls back."""
    suggestion = "face.delete"
    _props(ctx, "delete face feature")
    body, faces = _faces(ctx, "faces", "delete face feature", suggestion)
    return [{"command": suggestion, "params": {"name": ctx.feature["name"], "body": body, "faces": faces,
                                               "heal": True, "grow": False}}]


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


def _fillet_options(props: dict) -> None:
    kind = props.get("fillet_feature_type")
    if kind is None:
        raise NotMapped("Fusion did not give the fillet type", "solid.fillet")
    if kind == "FullRound":
        raise NotMapped("a full round fillet has no mapping", "solid.fillet with a large radius")
    if kind == "RuleFillet":
        raise NotMapped("a rule fillet has no mapping", "solid.fillet")
    if kind not in PLAIN_FILLETS:
        raise NotMapped(f"the fillet type {kind} has no mapping", "solid.fillet")
    if not _flag(props, "is_rolling_ball_corner", "corner type of the fillet", "solid.fillet"):
        raise NotMapped("a fillet with a setback corner has no mapping: Fusion's API gives no setback distances",
                        "solid.fillet with setbacks")


def _set_continuity(props: dict, edge_set: dict) -> str:
    """"Tangent" or "Curvature". The G2 flag of the feature, which older bundles carry, counts as curvature."""
    value = edge_set.get("continuity") or "Tangent"
    if value == "Connected":
        raise NotMapped("a fillet with connected (G0) continuity has no mapping", "solid.fillet")
    if _flag(props, "is_g2", "G2 flag of the fillet", "solid.fillet"):
        return "Curvature"
    return value


def _required(edge_set: dict, key: str, what: str, suggestion: str) -> dict:
    value = edge_set.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of an edge set", suggestion)
    return value


def _mid_points(ctx: FeatureContext, edge_set: dict) -> List[list]:
    points = []
    for mid in edge_set.get("mid_points") or []:
        position = (mid.get("position") or {}).get("value")
        if not isinstance(position, (int, float)) or not 0.0 < position < 1.0:
            raise NotMapped(f"a mid radius has the position {position}: it must lie between 0 and 1", "solid.fillet")
        points.append([position, ctx.length(None, mid.get("radius"))])
    return points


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
        if first.get("value") != last.get("value") or edge_set.get("mid_points"):
            start = edge_set.get("start_point_cm")
            if start is None:
                raise NotMapped("Fusion did not give the start vertex of the variable fillet: the start radius cannot be "
                                "placed", suggestion)
            params["start"] = [cm_to_mm(v) for v in start]
        mid = _mid_points(ctx, edge_set)
        if mid:
            params["mid"] = mid
        return params
    if kind == "AsymmetricFilletEdgeSet":
        if _set_continuity(props, edge_set) != "Tangent":
            raise NotMapped("an asymmetric fillet with curvature continuity has no mapping", suggestion)
        flipped = edge_set.get("is_flipped")
        if not isinstance(flipped, bool):
            raise NotMapped("Fusion did not give the flip flag of the asymmetric fillet", suggestion)
        one = _required(edge_set, "offset_one", "first distance", suggestion)
        two = _required(edge_set, "offset_two", "second distance", suggestion)
        return {"type": "two_distance", "distance": ctx.length("EdgeOffset1", one),
                "distance2": ctx.length("EdgeOffset2", two), "flip": flipped}
    raise NotMapped(f"the edge set {kind} has no mapping", suggestion)


def map_fillet(ctx: FeatureContext) -> List[dict]:
    """One solid.fillet for all edge sets: Fusion blends the sets together, and `edge_radii` gives each edge the radius of
    its set. Several sets are mapped only when every set has a constant radius and the same continuity. A chord length,
    variable or asymmetric set is mapped alone, because `edge_radii` carries constant radii only."""
    suggestion = "solid.fillet"
    props = _props(ctx, "fillet")
    _fillet_options(props)
    chain = _flag(props, "is_tangent_chain", "tangent chain flag of the fillet", suggestion)
    sets = props.get("edge_sets") or []
    if not sets:
        raise NotMapped("the fillet records no edge set", suggestion)
    kinds = {edge_set.get("type") for edge_set in sets}
    if len(sets) > 1 and kinds != {CONSTANT_SET}:
        raise NotMapped("a fillet with more than one edge set is mapped only when every set has a constant radius "
                        "(chord length, variable and asymmetric sets are not blended)", suggestion)
    continuity = {_set_continuity(props, edge_set) for edge_set in sets}
    if len(continuity) > 1:
        raise NotMapped("the edge sets have different continuity", suggestion)
    groups = _edge_groups(ctx)
    if not groups:
        raise NotMapped("the fillet records no edges", suggestion)
    if sorted(groups) != list(range(len(sets))):
        raise NotMapped(f"the fillet has {len(sets)} edge sets but picks for the sets {sorted(groups)}", suggestion)
    picks = [p for n in sorted(groups) for p in groups[n]]
    points = {n: [resolve_edge(ctx, p) for p in groups[n]] for n in groups}
    body = _one_body(ctx, picks, suggestion)
    params = {"name": ctx.feature["name"], "body": body, "edges": [pt for n in sorted(groups) for pt in points[n]],
              "tangent_chain": chain}

    if kinds != {CONSTANT_SET}:
        params.update(_single_set_params(ctx, props, sets[0], sets[0].get("type")))
        return [{"command": suggestion, "params": params}]
    for edge_set in sets:
        if edge_set.get("radius") is None:
            raise NotMapped("Fusion did not give the radius of an edge set", suggestion)
    # The model parameter of a radius is known by its role only when the feature has one set.
    radii = [ctx.length("Radius" if len(sets) == 1 else None, edge_set["radius"]) for edge_set in sets]
    params.update({"radius": radii[0], "type": "curvature" if continuity == {"Curvature"} else "constant"})
    if len(sets) > 1:
        # SolidCraft takes edge_radii only for the picked edges alone, so the chain is not grown. An edge that Fusion
        # added to the chain and the add-in did not record stays sharp, and only the check after the step can show it.
        params["edge_radii"] = [radii[n] for n in sorted(groups) for _ in groups[n]]
        params["tangent_chain"] = False
    return [{"command": suggestion, "params": params}]


def _thickness(props: dict, key: str, attr: str, what: str) -> Optional[dict]:
    """The recorded thickness, or None for a thickness that is absent or zero. A read that failed is an error."""
    if any(str(e).startswith(attr + ":") for e in props.get("read_errors", [])):
        raise NotMapped(f"the add-in could not read the {what} thickness of the shell", "solid.shell")
    value = props.get(key)
    if value is None or abs(value.get("value") or 0.0) <= THICKNESS_EPS:
        return None
    return value


def map_shell(ctx: FeatureContext) -> List[dict]:
    """The inputs are the faces to open, or a body for a closed hollow body. The thickness grows inside, or outside
    when only the outside thickness is set."""
    suggestion = "solid.shell"
    props = _props(ctx, "shell")
    shell_type = props.get("shell_type")
    if shell_type is None:
        raise NotMapped("Fusion did not give the shell type", suggestion)
    if shell_type != "Sharp":
        raise NotMapped(f"a {shell_type.lower() if isinstance(shell_type, str) else shell_type} shell has no mapping",
                        suggestion)
    chain = _flag(props, "is_tangent_chain", "tangent chain flag of the shell", suggestion)
    inside = _thickness(props, "inside_thickness", "insideThickness", "inside")
    outside = _thickness(props, "outside_thickness", "outsideThickness", "outside")
    if inside is None and outside is None:
        raise NotMapped("Fusion gave no wall thickness for the shell", suggestion)
    if inside is not None and outside is not None and abs(inside["value"] - outside["value"]) > THICKNESS_EPS:
        raise NotMapped("a shell with unequal inside and outside thicknesses has no mapping: SolidCraft's two-sided shell "
                        "splits one wall evenly", suggestion)

    inputs = [p for p in ctx.feature.get("picks", []) if p.get("role") == "inputs"]
    if not inputs:
        raise NotMapped("the shell records no input", suggestion)
    kinds = {p.get("kind") for p in inputs}
    if kinds == {"face"}:
        points = [resolve_face(ctx, p) for p in inputs]
        body = _one_body(ctx, inputs, suggestion)
    elif kinds == {"body"} and len(inputs) == 1:
        points, body = [], resolve_body(ctx, inputs[0])
    else:
        raise NotMapped("the shell inputs are not faces of one body or a single body", suggestion)

    if inside is not None and outside is not None:
        # SolidCraft's `both` takes the whole wall and puts half of it on each side.
        direction = "both"
        thickness = f"({ctx.length('innerThickness', inside)}) + ({ctx.length('outerThickness', outside)})"
    elif inside is not None:
        direction, thickness = "inside", ctx.length("innerThickness", inside)
    else:
        direction, thickness = "outside", ctx.length("outerThickness", outside)
    return [{"command": suggestion, "params": {"name": ctx.feature["name"], "body": body, "faces": points,
                                               "thickness": thickness, "direction": direction,
                                               "tangent_chain": chain}}]


def register(mappers: dict) -> None:
    mappers["OffsetFaces"] = map_offset_faces
    mappers["DeleteFace"] = map_delete_face
    mappers["Fillet"] = map_fillet
    mappers["Shell"] = map_shell
