"""Mappers for Offset Faces, Delete Face and Shell. The fillet mapper is in fillet.py.

The records are the add-in's, pinned by `fillet_properties`, `shell_properties`, `offset_faces_properties` and
`delete_face_properties` in schema/features/delete_face.schema.json. Faces and edges are picks with a world point. Each point goes
through resolve_face or resolve_edge, which check the face or edge that SolidCraft snaps it to. All picks of one
feature must lie on one body. A property that Fusion did not give (null) or an option with no SolidCraft command makes
the feature fall back.

Options of the shell with no mapping, and so a fallback: rounded corners and unequal inside and outside thicknesses.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..context import FeatureContext, NotMapped
from ..picks import resolve_body, resolve_face

THICKNESS_EPS = 1e-12


def props_of(ctx: FeatureContext, what: str) -> dict:
    props = ctx.feature.get("properties", {})
    if props.get("unreadable_picks"):
        raise NotMapped(f"the add-in could not read every pick of the {what}: {', '.join(props['unreadable_picks'])}", None)
    return props


def flag(props: dict, key: str, what: str, suggestion: str) -> bool:
    value = props.get(key)
    if not isinstance(value, bool):
        raise NotMapped(f"Fusion did not give the {what}", suggestion)
    return value


def one_body(ctx: FeatureContext, picks: List[dict], suggestion: str) -> str:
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
    return one_body(ctx, picks, suggestion), points


def map_offset_faces(ctx: FeatureContext) -> List[dict]:
    suggestion = "solid.offset_face"
    props = props_of(ctx, "offset faces feature")
    body, faces = _faces(ctx, "faces", "offset faces feature", suggestion)
    distance = ctx.length("distance", props.get("distance"))
    return [{"command": suggestion, "params": {"name": ctx.feature["name"], "body": body, "faces": faces,
                                               "distance": distance}}]


def map_delete_face(ctx: FeatureContext) -> List[dict]:
    """Fusion closes the gap of a deleted face with the faces around it, so the step heals. It does not grow the pick:
    a pick that cannot heal alone is refused and the feature falls back."""
    suggestion = "face.delete"
    props_of(ctx, "delete face feature")
    body, faces = _faces(ctx, "faces", "delete face feature", suggestion)
    return [{"command": suggestion, "params": {"name": ctx.feature["name"], "body": body, "faces": faces,
                                               "heal": True, "grow": False}}]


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
    props = props_of(ctx, "shell")
    shell_type = props.get("shell_type")
    if shell_type is None:
        raise NotMapped("Fusion did not give the shell type", suggestion)
    if shell_type != "Sharp":
        raise NotMapped(f"a {shell_type.lower() if isinstance(shell_type, str) else shell_type} shell has no mapping",
                        suggestion)
    chain = flag(props, "is_tangent_chain", "tangent chain flag of the shell", suggestion)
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
        body = one_body(ctx, inputs, suggestion)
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
    mappers["Shell"] = map_shell
