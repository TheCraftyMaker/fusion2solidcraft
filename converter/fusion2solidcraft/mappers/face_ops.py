"""Mappers for Offset Faces, Delete Face, Fillet and Shell.

The records are the add-in's, pinned by `fillet_properties`, `shell_properties`, `offset_faces_properties` and
`delete_face_properties` in schema/features/delete_face.schema.json. Faces and edges are picks with a world point. Each point goes
through resolve_face or resolve_edge, which check the face or edge that SolidCraft snaps it to. All picks of one
feature must lie on one body. A property that Fusion did not give (null) or an option with no SolidCraft command makes
the feature fall back.

Options with no mapping, and so a fallback: a fillet that is not constant-radius (variable, chord, full round, G2), a
fillet with a setback corner, a shell with rounded corners, a shell with both an inside and an outside thickness.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..context import FeatureContext, NotMapped
from ..picks import resolve_body, resolve_edge, resolve_face

CONSTANT_SET = "ConstantRadiusFilletEdgeSet"
# The add-in names Fusion's filletFeatureType. A constant-radius edge set comes with "Rule" in the fixture bundles.
CONSTANT_FILLETS = ("Rule", "Constant")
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
    if kind not in CONSTANT_FILLETS:
        raise NotMapped(f"the fillet type {kind} has no mapping", "solid.fillet")
    if _flag(props, "is_g2", "G2 flag of the fillet", "solid.fillet"):
        raise NotMapped("a G2 (curvature-continuous) fillet has no mapping", "solid.fillet with type curvature")
    if not _flag(props, "is_rolling_ball_corner", "corner type of the fillet", "solid.fillet"):
        raise NotMapped("a fillet with a setback corner has no mapping yet", "solid.fillet with setbacks")


def map_fillet(ctx: FeatureContext) -> List[dict]:
    """One solid.fillet for all edge sets: Fusion blends the sets together, and `edge_radii` gives each edge the radius of
    its set. Every set must have a constant radius: the add-in records no radii for a variable or chord-length set."""
    suggestion = "solid.fillet"
    props = _props(ctx, "fillet")
    _fillet_options(props)
    chain = _flag(props, "is_tangent_chain", "tangent chain flag of the fillet", suggestion)
    sets = props.get("edge_sets") or []
    if not sets:
        raise NotMapped("the fillet records no edge set", suggestion)
    for edge_set in sets:
        if edge_set.get("type") != CONSTANT_SET:
            raise NotMapped(f"the edge set {edge_set.get('type')} has no mapping: only constant radii are recorded",
                            "solid.fillet with type variable or chord")
        if edge_set.get("radius") is None:
            raise NotMapped("Fusion did not give the radius of an edge set", suggestion)
    groups = _edge_groups(ctx)
    if not groups:
        raise NotMapped("the fillet records no edges", suggestion)
    if sorted(groups) != list(range(len(sets))):
        raise NotMapped(f"the fillet has {len(sets)} edge sets but picks for the sets {sorted(groups)}", suggestion)
    picks = [p for n in sorted(groups) for p in groups[n]]
    points = {n: [resolve_edge(ctx, p) for p in groups[n]] for n in groups}
    body = _one_body(ctx, picks, suggestion)

    # The model parameter of a radius is known by its role only when the feature has one set.
    radii = [ctx.length("Radius" if len(sets) == 1 else None, edge_set["radius"]) for edge_set in sets]
    params = {"name": ctx.feature["name"], "body": body, "edges": [pt for n in sorted(groups) for pt in points[n]],
              "radius": radii[0], "type": "constant", "tangent_chain": chain}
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
    if inside is not None and outside is not None:
        raise NotMapped("a shell with both an inside and an outside thickness has no mapping", suggestion)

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

    if inside is not None:
        direction, thickness = "inside", ctx.length("innerThickness", inside)
    else:
        # The role of the outside thickness is not known, so its recorded expression is used.
        direction, thickness = "outside", ctx.length(None, outside)
    return [{"command": suggestion, "params": {"name": ctx.feature["name"], "body": body, "faces": points,
                                               "thickness": thickness, "direction": direction,
                                               "tangent_chain": chain}}]


def register(mappers: dict) -> None:
    mappers["OffsetFaces"] = map_offset_faces
    mappers["DeleteFace"] = map_delete_face
    mappers["Fillet"] = map_fillet
    mappers["Shell"] = map_shell
