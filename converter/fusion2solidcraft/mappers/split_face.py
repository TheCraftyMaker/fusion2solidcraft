"""Split Face to solid.split_face: a plane, the surface of a face, or sketch curves.

A split changes no shape, so the shape check cannot see a split in the wrong place. The mapper builds the step once,
compares the areas and centroids of its faces with the faces of Fusion's result, and undoes it."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped
from ..session import StepFailed
from ..units import point_mm
from ..vectors import cross, dot, norm, sub
from .face_tools import complete, face_of_pick, imported_bodies, plane_of, result_data, role_picks, scratch

SUGGESTION = "solid.split_face"
AREA_REL = 1e-3
CENTROID_MM = 0.05


def _line_plane(sketch: dict, curve: dict, pick: dict, direction) -> dict:
    """The plane through a straight sketch line and the split direction, which is the sketch normal by default."""
    t = sketch["transform"]
    rows = [t[0:3], t[4:7], t[8:11]]

    def world(v):
        return [dot(row, v) for row in rows]

    along = world(sub(curve["geometry"]["end"], curve["geometry"]["start"]))
    normal = cross(along, direction or world([0.0, 0.0, 1.0]))
    length = norm(normal)
    if length < 1e-9:
        raise NotMapped("the splitting line runs along the split direction", SUGGESTION)
    return {"origin": point_mm(pick["point"]), "normal": [round(c / length, 9) + 0.0 for c in normal]}


def _sketch_tool(ctx: FeatureContext, tools: List[dict], direction) -> dict:
    """The tool params of sketch curves. One straight line with a direction is a plane. Other curves cut along the
    sketch normal or the direction, and SolidCraft takes all the curves of the sketch."""
    if len({p["sketch_index"] for p in tools}) != 1:
        raise NotMapped("the splitting curves lie in more than one sketch", SUGGESTION)
    index = tools[0]["sketch_index"]
    sketch = ctx.bundle.sketch(index)
    curves = [c for c in sketch["curves"] if not c.get("construction")]
    if len(tools) == 1:
        curve = next((c for c in curves if c["id"] == tools[0]["curve_id"]), None)
        if curve is not None and curve.get("type") == "SketchLine":
            return {"plane": _line_plane(sketch, curve, tools[0], direction)}
    if {p["curve_id"] for p in tools} != {c["id"] for c in curves}:
        raise NotMapped("solid.split_face takes all the curves of a sketch, and Fusion picks a part of them", SUGGESTION)
    ref = ctx.sketch_refs.get(index)
    if ref is None:
        raise NotMapped(f"the sketch {index} of the splitting curves did not build in SolidCraft", SUGGESTION)
    params = {"sketch": ref[0]}
    if direction is not None:
        params["direction"] = direction
    return params


def _direction(ctx: FeatureContext) -> List[float]:
    picks = role_picks(ctx, "direction")
    if len(picks) != 1 or picks[0].get("kind") != "axis" or not picks[0].get("direction"):
        raise NotMapped("the direction of the split is not a construction or origin axis", SUGGESTION)
    return picks[0]["direction"]


def _tool(ctx: FeatureContext, split_type: str) -> dict:
    tools = role_picks(ctx, "tool")
    if not tools:
        raise NotMapped("the split face records no splitting tool", SUGGESTION)
    direction = _direction(ctx) if split_type == "AlongVector" else None
    if all(p.get("kind") == "sketch_curve" for p in tools):
        return _sketch_tool(ctx, tools, direction)
    if direction is not None:
        raise NotMapped("a split along a vector has a mapping for sketch curves only", SUGGESTION)
    if len(tools) != 1 or tools[0].get("kind") not in ("plane", "face"):
        kinds = ", ".join(sorted({str(p.get("kind")) for p in tools}))
        raise NotMapped(f"the splitting tool is a {kinds}, which has no mapping", SUGGESTION)
    tool = tools[0]
    if tool["kind"] == "face":
        owner, point, face = face_of_pick(ctx, tool)
        if not face.get("plane_normal"):
            return {"tool": {"body": owner, "point": point}}
    return {"plane": plane_of(ctx, tool, "splitting tool")}


def _faces(session, body: str) -> List[dict]:
    return session.topology(body).get("faces", [])


def _same_faces(ours: List[dict], theirs: List[dict]) -> bool:
    """True when each face of `theirs` has one face of `ours` with its area and its centroid."""
    left = list(ours)
    for face in theirs:
        match = next((f for f in left if abs(f["area"] - face["area"]) <= AREA_REL * face["area"]
                      and norm(sub(f["centroid"], face["centroid"])) <= CENTROID_MM), None)
        if match is None:
            return False
        left.remove(match)
    return not left


def _check_faces(ctx: FeatureContext, step: dict) -> None:
    """Raises NotMapped unless the faces after the step are the faces of Fusion's result."""
    bodies, data = result_data(ctx)
    session = ctx.session
    with scratch(session):
        try:
            session.batch([step])
        except StepFailed:
            return
        imported = imported_bodies(ctx, bodies, data)
        for body, fusion in zip(bodies, imported):
            ours = _faces(session, ctx.bodies.sc_name(body["token"]))
            theirs = _faces(session, fusion)
            if not _same_faces(ours, theirs):
                raise NotMapped(f"the split gives {len(ours)} faces that are not the {len(theirs)} faces of Fusion's "
                                "result", SUGGESTION)


def map_split_face(ctx: FeatureContext) -> List[dict]:
    split_type = ctx.feature.get("properties", {}).get("split_type")
    ignored = [] if split_type == "AlongVector" else ["picks direction"]
    complete(ctx, "split face", ignored)
    if split_type == "ClosestPoint":
        raise NotMapped("a split to the closest point has no mapping", SUGGESTION)
    if split_type not in ("SurfaceIntersection", "AlongVector"):
        raise NotMapped(f"the split type {split_type} has no mapping", SUGGESTION)
    picks = role_picks(ctx, "faces")
    if not picks or any(p.get("kind") != "face" for p in picks):
        raise NotMapped("the split face records no face to split", SUGGESTION)
    found = [face_of_pick(ctx, p) for p in picks]
    bodies = [body for body, _, _ in found]
    params = {"name": ctx.feature["name"], "faces": [point for _, point, _ in found]}
    if len(set(bodies)) == 1:
        params["body"] = bodies[0]
    else:
        params["face_bodies"] = bodies
    params.update(_tool(ctx, split_type))
    step = {"command": SUGGESTION, "params": params}
    _check_faces(ctx, step)
    return [step]


def register(mappers: dict) -> None:
    mappers["SplitFace"] = map_split_face
