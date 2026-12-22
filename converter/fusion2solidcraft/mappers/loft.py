"""Loft to solid.loft.

The record is the add-in's Loft record, pinned by schema/features/loft.schema.json. The picks with the role `section.n`
are the entities of section n: sketch profiles of one sketch, one planar face, the edges around a planar face or one sketch
point. The picks with the role `rail.n` are the curves of rail or centerline n, which must be sketch curves.

SolidCraft pairs the points of the sections itself, and it states its end conditions in another way than Fusion does.
So each loft is run and compared with Fusion's result before it is kept: a loft that is twisted, or that bulges in
another way, has the counts of Fusion's and only its surfaces show it. A direction end has more than one form in
SolidCraft, and the one that gives Fusion's shape is taken.
"""

from __future__ import annotations

import itertools
import math
from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..face_region import boundary_edges
from ..orientation import first_of_fusions_shape
from ..pick_base import _owner
from ..picks import resolve_edge, resolve_face
from ..profile_regions import sketch_regions
from ..topology import POINT_TOL_MM, edges_at, is_seam, surface_kind
from ..units import point_mm
from .loft_ends import FREE, PLAIN_END, end_forms, end_params
from .operation_bodies import operation_bodies

SUGGESTION = "solid.loft"
OPERATIONS = {"NewBody": "new", "Join": "join", "Cut": "cut", "Intersect": "intersect"}
SECTION_KINDS = "a sketch profile, a planar face or a sketch point"


def _required(props: dict, key: str, what: str):
    value = props.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the loft", SUGGESTION)
    return value


def _picks(ctx: FeatureContext, role: str) -> List[dict]:
    return [p for p in ctx.feature.get("picks", []) if p.get("role") == role]


def _sketch_point(ctx: FeatureContext, pick: dict) -> Dict[str, object]:
    """The SolidCraft sketch and point at the place of a Fusion sketch point."""
    name = ctx.sketches.get(pick.get("sketch_index"))
    if name is None:
        raise NotMapped(f"its sketch (timeline index {pick.get('sketch_index')}) was not built in SolidCraft", SUGGESTION)
    want = point_mm(pick["point_cm"])
    for point in ctx.session.sketch_inspect(name).get("points", []):
        if point.get("id") != "origin" and math.dist(point.get("world", []), want) <= POINT_TOL_MM:
            return {"sketch": name, "point": point["id"]}
    raise NotMapped(f"the sketch {name} has no point at {want} for the point section", SUGGESTION)


def _edge_loop_face(ctx: FeatureContext, picks: List[dict], number: int) -> Dict[str, object]:
    """The planar face whose whole boundary is the picked edges. SolidCraft takes no edges as a section."""
    body = _owner(ctx, picks[0])
    picked = {e["index"] for p in picks for e in edges_at(ctx, body, resolve_edge(ctx, p))}
    topo = ctx.topology(body)
    faces = [f for f in topo.get("faces", []) if surface_kind(f.get("surface_type")) == "plane"
             and {e["index"] for e in boundary_edges(topo, f) if not is_seam(e)} == picked]
    if len(faces) != 1 or any(p.get("body_token") != picks[0].get("body_token") for p in picks):
        raise NotMapped(f"the edges of section {number + 1} are not the boundary of one planar face, which SolidCraft "
                        "would need in their place", SUGGESTION)
    return {"face": faces[0].get("point") or faces[0].get("centroid"), "body": body}


def _section(ctx: FeatureContext, number: int) -> Dict[str, object]:
    """The section of solid.loft for section `number`, with exact_regions for a sketch profile."""
    picks = _picks(ctx, f"section.{number}")
    kinds = {p["kind"] for p in picks}
    if kinds == {"profile"}:
        return sketch_regions(ctx, picks, "loft", SUGGESTION)
    if not picks:
        raise NotMapped(f"the loft records no pick for section {number + 1}", SUGGESTION)
    if len(picks) == 1 and kinds == {"face"}:
        if picks[0].get("surface") != "Plane":
            raise NotMapped(f"section {number + 1} is a {picks[0].get('surface')} face, and SolidCraft lofts a planar face",
                            SUGGESTION)
        return {"face": resolve_face(ctx, picks[0]), "body": _owner(ctx, picks[0])}
    if kinds == {"edge"}:
        return _edge_loop_face(ctx, picks, number)
    if len(picks) == 1 and kinds == {"point"} and "sketch_index" in picks[0]:
        return _sketch_point(ctx, picks[0])
    raise NotMapped(f"section {number + 1} is not {SECTION_KINDS}", SUGGESTION)


def _chain(ctx: FeatureContext, picks: List[dict], what: str) -> Dict[str, object]:
    """The sketch and curves of a rail or centerline."""
    sketches = {p.get("sketch_index") for p in picks}
    if not picks or any(p["kind"] != "sketch_curve" for p in picks) or len(sketches) != 1:
        raise NotMapped(f"SolidCraft takes a {what} only as sketch curves of one sketch", SUGGESTION)
    index = sketches.pop()
    refs = [ctx.sketch_ref(index, p["curve_id"]) for p in picks]
    if ctx.sketches.get(index) is None or None in refs:
        raise NotMapped(f"SolidCraft did not draw the {what} of the loft", SUGGESTION)
    return {"sketch": ctx.sketches[index], "curves": [ref[1] for ref in refs]}


def _guides(ctx: FeatureContext, rails: List[dict]) -> Dict[str, object]:
    params: Dict[str, object] = {}
    for number, rail in enumerate(rails):
        if rail["is_centerline"]:
            params["centerline"] = _chain(ctx, _picks(ctx, f"rail.{number}"), "centerline")
        else:
            params.setdefault("rails", []).append(_chain(ctx, _picks(ctx, f"rail.{number}"), "rail"))
    return params


def _causes(props: dict) -> str:
    """What the loft uses beyond its sections, for the message of a loft whose shape differs."""
    causes = ["a closed loft"] if props.get("is_closed") else []
    causes += ["a centerline" if r["is_centerline"] else "a rail" for r in props.get("rails") or []]
    causes += [f"the {s['condition']['type']} end condition" for s in props.get("sections") or []
               if s.get("condition") and s["condition"]["type"] not in (FREE, "LoftPointSharpEndCondition")]
    if causes:
        return " with " + " and ".join(causes)
    return ": it pairs the points of the sections or joins them in another way"


def _touched(results: list) -> List[str]:
    return [name for result in results if isinstance(result, dict)
            for key in ("created_bodies", "changed_bodies") for name in result.get(key) or []]


def map_loft(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "loft")
    operation = _required(props, "operation", "operation")
    ensure_named("operation", operation, SUGGESTION)
    op = OPERATIONS.get(operation)
    if op is None:
        raise NotMapped(f"the operation {operation} has no mapping", "solid.loft with operation new_component")
    if not _required(props, "is_solid", "solid flag"):
        raise NotMapped("a surface loft has no mapping", "surface.loft")

    records = _required(props, "sections", "sections")
    params: Dict[str, object] = {"name": ctx.feature["name"], "operation": op}
    sections = [_section(ctx, n) for n in range(len(records))]
    for section in sections:
        if section.pop("exact_regions", False):
            params["exact_regions"] = True
    params.update(_guides(ctx, props.get("rails") or []))
    forms = [end_forms(sections[n], records[n]["condition"]) for n in (0, -1)]
    if ("rails" in params or "centerline" in params) and any(f != [PLAIN_END] for f in forms):
        raise NotMapped("SolidCraft takes no end condition with a rail or a centerline", SUGGESTION)
    params["sections"] = sections + sections[:1] if _required(props, "is_closed", "closed flag") else sections
    params.update(operation_bodies(ctx, op))

    trials = [{"command": "solid.loft", "params": {**params, **end_params(ends)}} for ends in itertools.product(*forms)]
    if ctx.suppressed:
        return trials[:1]
    mismatch = f"solid.loft does not give the shape of Fusion's result{_causes(props)}"
    return [first_of_fusions_shape(ctx, trials, mismatch, _touched)]


def register(mappers: dict) -> None:
    mappers["Loft"] = map_loft
