"""Where a hole starts: sketch points, or world positions with the recorded drill direction.

SolidCraft drills a sketch point into the material, whatever Fusion did. So the sketch is used only when each point lies on
a face that the recorded direction goes into. Every other hole goes at its world position with its direction. A position on
no face starts where it is (`from_position`), because SolidCraft refuses it otherwise or drills from the first face."""

from __future__ import annotations

from typing import Dict, List, Optional

from ..context import FeatureContext, NotMapped
from ..face_region import OUTSIDE, locate
from ..picks import resolve_edge
from ..topology import POINT_TOL_MM, face_distance, surface_kind
from ..units import point_mm
from ..vectors import dot, norm, unit

SUGGESTION = "solid.hole"
SKETCH_PLACEMENTS = ("SketchPointHolePositionDefinition", "SketchPointsHolePositionDefinition")
# The placements that hold the hole to other geometry. A hole at one of them keeps that link only through `references`.
LINKED_PLACEMENTS = ("OnEdgeHolePositionDefinition", "PlaneAndOffsetsHolePositionDefinition",
                     "AtCenterHolePositionDefinition")
PARALLEL = 1.0 - 1e-9
CURVE_POINTS = ("start", "end", "center")


def _faces_at(ctx: FeatureContext, bodies: List[str], p: List[float]) -> List[dict]:
    """The faces of the bodies that the point lies on."""
    found = []
    for body in bodies:
        topo = ctx.topology(body)
        for face in topo.get("faces", []):
            distance = face_distance(face, p)
            if distance is None or distance > POINT_TOL_MM:
                continue
            if surface_kind(face.get("surface_type")) != "plane" or locate(topo, face, p) != OUTSIDE:
                found.append(face)
    return found


def _drills_into(face: dict, direction: List[float]) -> bool:
    normal = face.get("plane_normal")
    return bool(normal) and dot(unit(normal), direction) < -PARALLEL


def _world(transform: List[float], local: List[float]) -> List[float]:
    """The world point in mm of a point in sketch space (cm)."""
    return point_mm([sum(transform[4 * row + col] * local[col] for col in range(3)) + transform[4 * row + 3]
                     for row in range(3)])


def _sketch_point_ids(ctx: FeatureContext, index: int, sketch: dict) -> List[tuple]:
    """(world point, SolidCraft point id) of each point of the sketch that the converter can name."""
    found = [(p["geometry"], "f_" + p["id"]) for p in sketch["points"]]
    for curve in sketch["curves"]:
        ref = ctx.sketch_ref(index, curve["id"])
        if ref is not None:
            found += [(curve["geometry"][end], f"{ref[1]}.{end}") for end in CURVE_POINTS if end in curve["geometry"]]
    return [(_world(sketch["transform"], local), sid) for local, sid in found]


def _sketch_form(ctx: FeatureContext, points: List[dict], bodies: List[str], direction: List[float]) -> Optional[dict]:
    """The sketch and point ids of a hole at sketch points, or None when SolidCraft would not drill it as Fusion did."""
    indexes = {p["sketch_index"] for p in points}
    if len(indexes) != 1:
        return None
    index = indexes.pop()
    name = ctx.sketches.get(index)
    if name is None:
        return None
    sketch = ctx.bundle.sketch(index)
    normal = [sketch["transform"][4 * row + 2] for row in range(3)]
    if abs(dot(unit(normal), direction)) < PARALLEL:
        return None
    ids = _sketch_point_ids(ctx, index, sketch)
    chosen = []
    for point in points:
        world = point_mm(point["point_cm"])
        faces = _faces_at(ctx, bodies, world)
        sid = next((s for at, s in ids if norm([a - b for a, b in zip(at, world)]) <= POINT_TOL_MM), None)
        if sid is None or not faces or not all(_drills_into(f, direction) for f in faces):
            return None
        chosen.append(sid)
    return {"sketch": name, "points": chosen}


def _references(ctx: FeatureContext, placement: dict) -> List[dict]:
    """The `references` that keep the hole on its edges or on the centre of its circle."""
    picks = {p["role"]: p for p in ctx.feature.get("picks", []) if p.get("role") in ("ref1", "ref2", "center")}
    if "center" in picks:
        return [{"circle": resolve_edge(ctx, picks["center"])}]
    found = []
    for role, key in (("ref1", "offset_one"), ("ref2", "offset_two")):
        if role in picks:
            found.append({"edge": resolve_edge(ctx, picks[role]), "distance": ctx.length(None, placement.get(key))})
    return found


def placements(ctx: FeatureContext, props: dict, bodies: List[str]) -> List[Dict[str, object]]:
    """The placement parameters of each solid.hole step of the feature: one step, or one for each position."""
    direction = props.get("direction")
    if not direction:
        raise NotMapped("Fusion did not give the drill direction of the hole", SUGGESTION)
    direction = unit(direction)
    placement = props.get("placement") or {}
    at_points = placement.get("type") in SKETCH_PLACEMENTS
    points = props.get("sketch_points") or []
    if at_points and points:
        form = _sketch_form(ctx, points, bodies, direction)
        if form is not None:
            return [form]
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): the holes are placed by their "
                            "positions and are not linked to the sketch points")
        positions = [p["point_cm"] for p in points]
    else:
        positions = [props.get("position")]
    if not all(positions):
        raise NotMapped("Fusion did not give the position of the hole", SUGGESTION)
    found = []
    for position in positions:
        at = point_mm(position)
        params: Dict[str, object] = {"position": at, "direction": direction}
        if not _faces_at(ctx, bodies, at):
            params["from_position"] = True
        elif not at_points:
            references = _references(ctx, placement)
            if references:
                params["references"] = references
        found.append(params)
    if placement.get("type") in LINKED_PLACEMENTS and not all("references" in f for f in found):
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): the hole is placed by its position and "
                            "is not linked to the edges that place it in Fusion")
    return found
