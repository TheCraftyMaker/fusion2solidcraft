"""Body operations: Remove, Split Body, Combine, Move and Copy/Paste Body.

The records are the add-in's records, pinned by split_body_properties, combine_properties, move_properties,
remove_properties and copy_paste_body_properties in schema/feature.schema.json. Bodies are found by their native token
(picks.resolve_body), faces by their world point (picks.resolve_face). A record that the add-in could not read, or that
has a picked entity with no record kind (`unreadable_picks`), makes the feature fall back: the selection is not complete.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from ..check import _flat_bbox
from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..picks import resolve_body, resolve_face
from ..topology import POINT_TOL_MM, surface_kind
from ..units import cm_to_mm, point_mm

COMBINE_OPERATIONS = {"Join": "join", "Cut": "cut", "Intersect": "intersect"}
PARALLEL_TOL = 1e-9


def _props(ctx: FeatureContext) -> dict:
    return ctx.feature.get("properties", {})



def _bodies(ctx: FeatureContext, role: str) -> List[dict]:
    return [p for p in ctx.feature.get("picks", []) if p.get("kind") == "body" and p.get("role") == role]


def _token(ctx: FeatureContext, pick: dict) -> Optional[str]:
    token = pick.get("token")
    if token and ctx.bodies.has(token):
        return token
    return ctx.bodies.find(pick.get("component"), pick["name"]) if pick.get("name") else None


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unit(v: Sequence[float]) -> List[float]:
    n = math.sqrt(_dot(v, v))
    return [x / n for x in v]


def _cross(a: Sequence[float], b: Sequence[float]) -> List[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _clean(v: float) -> float:
    return round(v, 9) + 0.0


def map_remove(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "remove")
    picks = _bodies(ctx, "item")
    if not picks:
        raise NotMapped("the remove records no body", "solid.remove")
    names = [resolve_body(ctx, p) for p in picks]
    for pick in picks:
        token = _token(ctx, pick)
        if token:
            ctx.bodies.drop(token)
    return [{"command": "solid.remove", "params": {"name": ctx.feature["name"], "bodies": names}}]


def _bbox_corners(ctx: FeatureContext, body: str) -> List[List[float]]:
    flat = _flat_bbox(ctx.session.measure([body])["bodies"][0]["bbox"])
    lo, hi = flat[:3], flat[3:]
    return [[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def _tool_planes(ctx: FeatureContext, tool: str) -> List[Tuple[List[float], List[float]]]:
    """(point, unit normal) in mm of each face of a solid splitting tool. Every face must be planar: SolidCraft cannot
    tell which faces of a curved tool Fusion extends."""
    planes = []
    for face in ctx.topology(tool).get("faces", []):
        if surface_kind(face.get("surface_type")) != "plane" or not face.get("plane_normal"):
            raise NotMapped(f"the splitting tool {tool} has a face that is not a plane, so the faces that cut are not "
                            "known", "solid.split_body with a face of the tool")
        planes.append((list(face.get("point") or face["centroid"]), _unit(face["plane_normal"])))
    return planes


def _cutting_chain(ctx: FeatureContext, target: str, planes) -> Tuple[List[float], List[float]]:
    """The planes of a solid tool that cross the target: one normal n and the offsets along n, ascending.

    SolidCraft keeps the original body on the side that the plane normal points to, so splitting "the body" at the
    offsets in this order leaves each next plane inside the original."""
    corners = _bbox_corners(ctx, target)
    crossing = []
    for point, normal in planes:
        d = [_dot(normal, c) - _dot(normal, point) for c in corners]
        if min(d) < -POINT_TOL_MM and max(d) > POINT_TOL_MM:
            crossing.append((point, normal))
    if not crossing:
        raise NotMapped(f"no face of the splitting tool crosses {target}", "solid.split_body")
    n = crossing[0][1]
    offsets: List[float] = []
    for point, normal in crossing:
        if sum(c * c for c in _cross(n, normal)) > PARALLEL_TOL:
            raise NotMapped("the faces of the splitting tool that cross the body are not parallel",
                            "one solid.split_body per face of the tool")
        d = _dot(n, point)
        if not any(abs(d - o) <= POINT_TOL_MM for o in offsets):
            offsets.append(d)
    return n, sorted(offsets)


def _is_line(ctx: FeatureContext, pick: dict) -> bool:
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    curve = next((c for c in sketch["curves"] if c["id"] == pick["curve_id"]), None)
    return curve is not None and curve.get("type") == "SketchLine"


def _line_plane(ctx: FeatureContext, pick: dict) -> dict:
    """The plane through a straight sketch line along the sketch normal, in mm."""
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    curve = next((c for c in sketch["curves"] if c["id"] == pick["curve_id"]), None)
    if curve is None or curve.get("type") != "SketchLine":
        raise NotMapped(f"the splitting tool is the sketch curve {pick['curve_id']}, which is not a straight line",
                        "solid.split_body with sketch and line")
    t = sketch["transform"]
    rows = [[t[0], t[1], t[2]], [t[4], t[5], t[6]], [t[8], t[9], t[10]]]

    def to_world(v):
        return [_dot(row, v) for row in rows]

    g = curve["geometry"]
    direction = to_world([e - s for s, e in zip(g["start"], g["end"])])
    normal = _cross(direction, to_world([0.0, 0.0, 1.0]))
    if _dot(normal, normal) < PARALLEL_TOL:
        raise NotMapped("the splitting line has no direction in its sketch plane", "solid.split_body")
    return {"origin": point_mm(pick["point"]), "normal": [_clean(c) for c in _unit(normal)]}


def map_split_body(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "split body")
    extended = _props(ctx).get("is_splitting_tool_extended")
    if extended is None:
        raise NotMapped("Fusion did not give whether the splitting tool is extended", "solid.split_body")
    targets = [resolve_body(ctx, p) for p in _bodies(ctx, "bodies")]
    if not targets:
        raise NotMapped("the split body records no body to split", "solid.split_body")
    tools = [p for p in ctx.feature.get("picks", []) if p.get("role") == "tool"]
    if len(tools) != 1:
        raise NotMapped(f"the split body records {len(tools)} splitting tools, not one", "solid.split_body")
    tool = tools[0]
    split = _SPLITTERS.get(tool["kind"])
    if split is None:
        raise NotMapped(f"the splitting tool is a {tool['kind']}, which has no mapping", "solid.split_body")
    name = ctx.feature["name"]
    steps: List[dict] = []
    for params in split(ctx, tool, targets, extended):
        params["name"] = name if not steps else f"{name} ({len(steps) + 1})"
        steps.append({"command": "solid.split_body", "params": params})
    return steps


def _split_by_face(ctx: FeatureContext, tool: dict, targets: List[str], extended: bool) -> List[dict]:
    point = resolve_face(ctx, tool)
    owner = ctx.bodies.sc_name(tool["body_token"])
    split = []
    for target in targets:
        params = {"body": target, "tool": {"body": owner, "point": point}}
        if not extended:
            params["tool_sheet"] = "faces"
        split.append(params)
    return split


def _split_by_body(ctx: FeatureContext, tool: dict, targets: List[str], extended: bool) -> List[dict]:
    if not extended:
        raise NotMapped("a solid splitting tool that is not extended cuts with its faces as they are",
                        "solid.split_body with tool_sheet faces")
    planes = _tool_planes(ctx, resolve_body(ctx, tool))
    split = []
    for target in targets:
        n, offsets = _cutting_chain(ctx, target, planes)
        for d in offsets:
            split.append({"body": target, "plane": {"origin": [_clean(c * d) for c in n], "normal": [_clean(c) for c in n]}})
    return split


def _split_by_curve(ctx: FeatureContext, tool: dict, targets: List[str], extended: bool) -> List[dict]:
    if not extended:
        raise NotMapped("a sketch curve that is not extended cuts only where it spans the body",
                        "solid.split_body with extend false")
    if _is_line(ctx, tool):
        plane = _line_plane(ctx, tool)
        return [{"body": target, "plane": plane} for target in targets]
    ref = ctx.sketch_ref(tool["sketch_index"], tool["curve_id"])
    if ref is None:
        raise NotMapped(f"the splitting tool is the curve {tool['curve_id']} of sketch {tool['sketch_index']}, which "
                        "did not build in SolidCraft or has no known curve id", "solid.split_body with sketch and line")
    return [{"body": target, "sketch": ref[0], "line": ref[1]} for target in targets]


_SPLITTERS = {"face": _split_by_face, "body": _split_by_body, "sketch_curve": _split_by_curve}


def map_combine(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "combine")
    props = _props(ctx)
    ensure_named("operation", props.get("operation"), "solid.combine")
    operation = COMBINE_OPERATIONS.get(props.get("operation"))
    if operation is None:
        raise NotMapped(f"the combine operation {props.get('operation')} has no mapping", "solid.combine")
    if props.get("is_keep_tool_bodies") is None:
        raise NotMapped("Fusion did not give whether the combine keeps its tool bodies", "solid.combine")
    if props.get("is_new_component") is None or props["is_new_component"]:
        raise NotMapped("a combine into a new component has no mapping yet", "solid.combine with new_component")
    targets, tools = _bodies(ctx, "target"), _bodies(ctx, "tools")
    if len(targets) != 1 or not tools:
        raise NotMapped(f"the combine records {len(targets)} target bodies and {len(tools)} tool bodies, "
                        "not one target and at least one tool", "solid.combine")
    params: Dict[str, object] = {"name": ctx.feature["name"], "target": resolve_body(ctx, targets[0]),
                                 "tools": [resolve_body(ctx, p) for p in tools], "operation": operation}
    if props["is_keep_tool_bodies"]:
        params["keep_tools"] = True
    return [{"command": "solid.combine", "params": params}]


def map_move(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "move")
    m = _props(ctx).get("transform")
    if m is None:
        raise NotMapped("Fusion did not give the transform of the move", "solid.move")
    picks = ctx.feature.get("picks", [])
    if not picks or any(p.get("kind") != "body" for p in picks):
        raise NotMapped("the move picks something other than bodies", "solid.move on faces or sketches")
    params: Dict[str, object] = {"name": ctx.feature["name"], "bodies": [resolve_body(ctx, p) for p in picks]}
    shift = [cm_to_mm(m[3]), cm_to_mm(m[7]), cm_to_mm(m[11])]
    rotation = m[0:3] + m[4:7] + m[8:11]
    if all(abs(a - b) < 1e-12 for a, b in zip(rotation, [1, 0, 0, 0, 1, 0, 0, 0, 1])):
        params["translate"] = shift
    else:
        params["matrix"] = (m[0:3] + [shift[0]] + m[4:7] + [shift[1]] + m[8:11] + [shift[2]] + [0, 0, 0, 1])
    return [{"command": "solid.move", "params": params}]


def map_copy_paste_body(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "copy and paste")
    picks = _bodies(ctx, "source")
    if not picks:
        raise NotMapped("the copy and paste records no source body", "solid.move with copy")
    created = ctx.result_bodies()
    if len(created) != len(picks):
        raise NotMapped(f"the copy and paste has {len(picks)} source bodies and {len(created)} result bodies",
                        "solid.move with copy")
    sources = [resolve_body(ctx, p) for p in picks]
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in created]
    return [{"command": "solid.move",
             "params": {"name": ctx.feature["name"], "bodies": sources, "copy": True, "body_names": names}}]


def register(mappers: dict) -> None:
    mappers["Remove"] = map_remove
    mappers["SplitBody"] = map_split_body
    mappers["Combine"] = map_combine
    mappers["Move"] = map_move
    mappers["CopyPasteBody"] = map_copy_paste_body
