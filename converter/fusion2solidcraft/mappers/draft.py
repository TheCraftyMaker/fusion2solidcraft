"""Draft: from a fixed plane to solid.draft, and from a parting plane to solid.parting_draft.

The sign of SolidCraft's angle against Fusion's is not in the record, so both signs, and both methods of a parting
draft, are built and the one with the shape of Fusion's result is kept."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped, ensure_named
from ..orientation import first_of_fusions_shape
from ..topology import surface_kind
from ..vectors import cross, norm
from .extent_fields import angle_field
from .face_ops import one_body
from .face_tools import complete, face_of_pick, plane_of, role_picks

PARALLEL_TOL = 1e-6
NO_SHAPE = "no SolidCraft draft has the shape of Fusion's result"
TWO_SIDED = NO_SHAPE + ": solid.parting_draft drafts both sides of the parting plane"


def _faces(ctx: FeatureContext, suggestion: str):
    picks = role_picks(ctx, "faces")
    if not picks or any(p.get("kind") != "face" for p in picks):
        raise NotMapped("the draft picks something other than faces", suggestion)
    found = [face_of_pick(ctx, p) for p in picks]
    return one_body(ctx, picks, suggestion), found


def _angle(ctx: FeatureContext, extent: dict, suggestion: str) -> str:
    angle = extent.get("angle")
    if not angle:
        raise NotMapped("Fusion gave no angle for the draft", suggestion)
    expression = ctx.params.expr_for(ctx.index, angle["role"]) if angle.get("role") else None
    return expression or angle_field(ctx, angle)


def _extent(props: dict, suggestion: str) -> dict:
    extent = props.get("extent") or {}
    if extent.get("type") != "AngleExtentDefinition":
        raise NotMapped("a draft with two angles has no mapping", suggestion)
    return extent


def _fixed_plane(ctx: FeatureContext, props: dict) -> dict:
    suggestion = "solid.draft"
    extent = _extent(props, suggestion)
    if extent.get("is_symmetric") is not False:
        raise NotMapped("a symmetric draft has no mapping", suggestion)
    ensure_named("angle mode", props.get("angle_mode"), suggestion)
    planes = role_picks(ctx, "plane")
    if len(planes) != 1:
        raise NotMapped(f"the draft records {len(planes)} fixed planes, not one", suggestion)
    body, found = _faces(ctx, suggestion)
    angle = _angle(ctx, extent, suggestion)
    step = {"command": suggestion, "params": {"name": ctx.feature["name"], "body": body,
                                              "faces": [point for _, point, _ in found], "angle": angle,
                                              "neutral": plane_of(ctx, planes[0], "fixed plane of the draft")}}
    trials = [step, dict(step, params=dict(step["params"], angle=f"-({angle})"))]
    if props.get("is_direction_flipped"):
        trials.reverse()
    return first_of_fusions_shape(ctx, trials, NO_SHAPE)


def _is_cap(face: dict, normal: List[float]) -> bool:
    """A face across the parting plane's normal, which a parting draft leaves alone."""
    return (surface_kind(face.get("surface_type")) == "plane" and bool(face.get("plane_normal"))
            and norm(cross(face["plane_normal"], normal)) <= PARALLEL_TOL)


def _parting_line(ctx: FeatureContext, props: dict) -> dict:
    """SolidCraft drafts every wall of the body away from the plane and keeps the faces in `exclude`."""
    suggestion = "solid.parting_draft"
    if props.get("parting_line_type") != "Fixed":
        raise NotMapped("a draft from a moving parting line has no mapping", suggestion)
    tools = role_picks(ctx, "parting")
    if len(tools) != 1 or tools[0].get("kind") not in ("plane", "face"):
        raise NotMapped("a parting line along curves has no mapping: SolidCraft takes a parting plane", suggestion)
    extent = _extent(props, suggestion)
    body, found = _faces(ctx, suggestion)
    plane = plane_of(ctx, tools[0], "parting tool of the draft")
    picked = {face["index"] for _, _, face in found}
    exclude = [f["point"] for f in ctx.topology(body).get("faces", [])
               if f["index"] not in picked and not _is_cap(f, plane["normal"])]
    params = {"name": ctx.feature["name"], "body": body, "plane": plane, "angle": _angle(ctx, extent, suggestion),
              "method": "shrink"}
    if exclude:
        params["exclude"] = exclude
    step = {"command": suggestion, "params": params}
    mismatch = NO_SHAPE if extent.get("is_symmetric") else TWO_SIDED
    return first_of_fusions_shape(ctx, [step, dict(step, params=dict(params, method="enlarge"))], mismatch)


def map_draft(ctx: FeatureContext) -> List[dict]:
    kind = ctx.feature.get("properties", {}).get("draft_type")
    if kind == "FixedPlane":
        return [_fixed_plane(ctx, complete(ctx, "draft", ["picks parting"]))]
    if kind == "PartingLine":
        return [_parting_line(ctx, complete(ctx, "draft", ["picks plane"]))]
    raise NotMapped(f"the draft type {kind} has no mapping", "solid.draft")


def register(mappers: dict) -> None:
    mappers["Draft"] = map_draft
