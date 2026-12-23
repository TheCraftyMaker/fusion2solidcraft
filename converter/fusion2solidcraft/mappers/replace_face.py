"""Replace Face to solid.replace_face, for planar faces and one planar target.

Fusion's API gives no source faces. They are the planar faces of the body whose plane Fusion's result no longer has."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped
from ..topology import POINT_TOL_MM, surface_kind
from ..vectors import dot, sub, unit
from .face_tools import complete, imported_bodies, plane_of, result_data, role_picks, scratch

SUGGESTION = "solid.replace_face"
PARALLEL_DOT = 1 - 1e-9


def _is_plane(face: dict) -> bool:
    return surface_kind(face.get("surface_type")) == "plane" and bool(face.get("plane_normal"))


def _same_plane(a: dict, b: dict) -> bool:
    n = unit(a["plane_normal"])
    return dot(n, unit(b["plane_normal"])) >= PARALLEL_DOT and abs(dot(n, sub(b["point"], a["point"]))) <= POINT_TOL_MM


def _sources(ctx: FeatureContext, body: str, bodies: List[dict], data: bytes) -> List[List[float]]:
    before = [f for f in ctx.topology(body).get("faces", []) if _is_plane(f)]
    with scratch(ctx.session):
        fusion = imported_bodies(ctx, bodies, data)[0]
        after = [f for f in ctx.session.topology(fusion).get("faces", []) if _is_plane(f)]
    gone = [f["point"] for f in before if not any(_same_plane(f, g) for g in after)]
    if not gone:
        raise NotMapped("the source faces are not known: Fusion's result has every planar face of the body", SUGGESTION)
    return gone


def map_replace_face(ctx: FeatureContext) -> List[dict]:
    complete(ctx, "replace face")
    targets = role_picks(ctx, "target")
    if len(targets) != 1 or targets[0].get("kind") not in ("plane", "face"):
        raise NotMapped("the replace face target is not one plane or planar face", SUGGESTION)
    bodies, data = result_data(ctx)
    if len(bodies) != 1:
        raise NotMapped(f"the replace face changes {len(bodies)} bodies, not one", SUGGESTION)
    body = ctx.bodies.sc_name(bodies[0]["token"])
    target = plane_of(ctx, targets[0], "replace face target")
    return [{"command": SUGGESTION, "params": {"name": ctx.feature["name"], "body": body,
                                               "faces": _sources(ctx, body, bodies, data), "target": target}}]


def register(mappers: dict) -> None:
    mappers["ReplaceFace"] = map_replace_face
