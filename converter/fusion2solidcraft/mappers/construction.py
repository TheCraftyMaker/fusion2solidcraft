"""Construction planes, axes and points from the definition that the add-in records.

The record has `properties.definition` (type, method, expressions, values) and the entities of the method as picks, with
the property name of the definition as role. A method maps when SolidCraft has a construct command for it and every
entity is a pick that SolidCraft can name: an origin or construction plane or axis by name, a construction point by
name, a face, edge or vertex by its world point. A face or edge pick goes through the same checks as the picks of other features.

A method with no mapping, a definition that did not read, or a wrong number of entities makes the item fall back.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

from ..context import FeatureContext, NotMapped
from ..picks import Unresolved, curve_kind, resolve_edge, resolve_face
from ..topology import POINT_TOL_MM
from ..units import point_mm
from ..vectors import dot, norm, sub

ORIGIN_PLANES = {"XY": (0.0, 0.0, 1.0), "XZ": (0.0, 1.0, 0.0), "YZ": (1.0, 0.0, 0.0)}  # SolidCraft's normals
ORDINALS = ("One", "Two", "Three")
LINES = ("edge", "axis")
PLANES = ("plane", "face")
POINTS = ("vertex", "construct_point", "point")


def recorded(ctx: FeatureContext) -> Optional[dict]:
    """The definition of the item, or None for a bundle from an add-in that did not record one."""
    props = ctx.feature.get("properties", {})
    definition = props.get("definition")
    if definition is None:
        if any(str(e).startswith("definition:") for e in props.get("read_errors", [])):
            raise NotMapped("the add-in could not read the definition")
        return None
    if props.get("unreadable_picks") or props.get("read_errors"):
        raise NotMapped("the add-in could not read every part of the definition")
    return definition


def _rank(role: str) -> Tuple[int, str]:
    for n, ordinal in enumerate(ORDINALS):
        if role.endswith(ordinal):
            return n, role
    return len(ORDINALS), role


def _by_kind(picks: List[dict], kinds: Tuple[str, ...]) -> List[dict]:
    return sorted((p for p in picks if p.get("kind") in kinds), key=lambda p: _rank(p.get("role", "")))


def _vertex(ctx: FeatureContext, pick: dict) -> List[float]:
    """The world point in mm of a vertex pick, after an edge of its body that ends there was found."""
    token = pick.get("body_token")
    if not token or not ctx.bodies.has(token):
        raise Unresolved("the vertex pick belongs to a body that is not in SolidCraft")
    body = ctx.bodies.sc_name(token)
    p = point_mm(pick["point_cm"])
    for edge in ctx.topology(body).get("edges", []):
        if any(norm(sub(end, p)) <= POINT_TOL_MM for end in (edge.get("start"), edge.get("end")) if end):
            return p
    raise Unresolved(f"no vertex of {body} lies at {p}")


def _ref(ctx: FeatureContext, pick: dict):
    kind = pick.get("kind")
    if kind == "face":
        return {"face": resolve_face(ctx, pick)}
    if kind == "edge":
        return {"edge": resolve_edge(ctx, pick)}
    if kind == "vertex":
        return {"vertex": _vertex(ctx, pick)}
    if kind == "plane":
        return pick["name"]
    if kind == "axis":
        return pick["name"]
    if kind == "point":
        return {"point": point_mm(pick["point_cm"])}
    if kind == "construct_point":
        return {"construct_point": pick["name"]}
    raise NotMapped(f"a {kind} pick has no mapping")


def _expect(picks: List[dict], count: int, what: str) -> List[dict]:
    if len(picks) != count:
        raise NotMapped(f"the {what} needs {count} entities, the add-in recorded {len(picks)}")
    return picks


def _expression(definition: dict, what: str, *keys: str) -> dict:
    found = definition.get("expressions", {})
    chosen = next((found[k] for k in keys if k in found), None)
    if chosen is None and len(found) == 1:
        chosen = next(iter(found.values()))
    if chosen is None:
        raise NotMapped(f"the definition records no {what}")
    return chosen


def _angle(ctx: FeatureContext, expression: dict) -> str:
    text = (expression.get("expression") or "").strip()
    if text:
        return ctx.params.convert(text)
    import math
    return f"{math.degrees(expression['value'])} deg"


def _fraction(definition: dict) -> float:
    value = _expression(definition, "distance", "distance")["value"]
    if not 0.0 <= value <= 1.0:
        raise NotMapped(f"the distance along the path is {value:g}, a value between 0 and 1 is needed")
    return value


Handler = Callable[[FeatureContext, dict, List[dict]], Tuple[str, dict]]


def _offset(ctx, d, picks):
    (base,) = _expect(_by_kind(picks, PLANES), 1, "offset plane")
    offset = ctx.length("AlongDistance", _expression(d, "offset", "offset"))
    if base["kind"] != "plane" or base["name"] not in ORIGIN_PLANES:
        raise NotMapped("an offset from a face or a construction plane has no mapping: the side of the offset follows "
                        "a normal that SolidCraft may not share", "construct.plane.offset")
    normal = base.get("normal")
    if not normal:
        raise NotMapped("the origin plane records no normal, so the side of the offset is not known")
    if dot(normal, ORIGIN_PLANES[base["name"]]) < 0:
        offset = f"-({offset})"
    return "construct.plane.offset", {"base": _ref(ctx, base), "offset": offset}


def _plane_at_angle(ctx, d, picks):
    (line,) = _expect(_by_kind(picks, LINES), 1, "plane at an angle")
    (base,) = _expect(_by_kind(picks, PLANES), 1, "plane at an angle")
    angle = _angle(ctx, _expression(d, "angle", "angle"))
    return "construct.plane.at_angle", {"angle": angle, "axis": _ref(ctx, line), "base": _ref(ctx, base)}


def _offset_through_point(ctx, d, picks):
    (base,) = _expect(_by_kind(picks, PLANES), 1, "plane through a point")
    (through,) = _expect(_by_kind(picks, POINTS), 1, "plane through a point")
    return "construct.plane.offset", {"base": _ref(ctx, base), "through": _ref(ctx, through)}


def _tangent(ctx, d, picks):
    """The face is the `tangentFace`. The plane or planar face of `planarEntity` goes to SolidCraft as `reference`."""
    faces = [p for p in picks if p.get("role") == "tangentFace" and p.get("kind") == "face"]
    others = [p for p in picks if p.get("role") != "tangentFace"]
    if len(faces) != 1 or len(others) > 1 or any(p.get("kind") not in PLANES for p in others):
        raise NotMapped("a tangent plane needs one tangentFace and at most one planarEntity")
    params = {"face": _ref(ctx, faces[0])}
    if others:
        params["reference"] = _ref(ctx, others[0])
    angle = d.get("expressions", {}).get("angle")
    if angle and abs(angle["value"]) > 1e-12:
        params["angle"] = _angle(ctx, angle)
    return "construct.plane.tangent", params


def _straight_edge(ctx, d, picks):
    if any(curve_kind(p.get("curve")) != "line" for p in picks if p.get("kind") == "edge"):
        raise NotMapped("an axis through a curved edge has no mapping", "construct.axis.edge")
    return _typed("construct.axis.edge", {"edge": ("edge",)}, "axis through an edge")(ctx, d, picks)


def _pair(command: str, kinds: Tuple[str, ...], keys: Tuple[str, ...], what: str) -> Handler:
    def handler(ctx, d, picks):
        chosen = _expect(_by_kind(picks, kinds), len(keys), what)
        _expect(picks, len(keys), what)
        return command, {k: _ref(ctx, p) for k, p in zip(keys, chosen)}
    return handler


def _typed(command: str, spec: Dict[str, Tuple[str, ...]], what: str) -> Handler:
    """A command whose keys each take one pick of the given kinds."""
    def handler(ctx, d, picks):
        _expect(picks, len(spec), what)
        params, used = {}, set()
        for key, kinds in spec.items():
            found = [p for p in _by_kind(picks, kinds) if id(p) not in used]
            if not found:
                raise NotMapped(f"the {what} has no {'/'.join(kinds)} entity for {key}")
            used.add(id(found[0]))
            params[key] = _ref(ctx, found[0])
        return command, params
    return handler


def _on_path(family: str) -> Handler:
    def handler(ctx, d, picks):
        (path,) = _expect(_by_kind(picks, ("edge",)), 1, f"{family} on a path")
        return f"construct.{family}.along_path", {"path": _ref(ctx, path), "t": _fraction(d)}
    return handler


PLANE_METHODS: Dict[str, Handler] = {
    "Offset": _offset,
    "OffsetThroughPoint": _offset_through_point,
    "AtAngle": _plane_at_angle,
    "Midplane": _pair("construct.plane.midplane", PLANES, ("a", "b"), "midplane"),
    "TwoEdges": _pair("construct.plane.two_edges", LINES, ("a", "b"), "plane through two edges"),
    "ThreePoints": _pair("construct.plane.three_points", POINTS, ("a", "b", "c"), "plane through three points"),
    "Tangent": _tangent,
    "DistanceOnPath": _on_path("plane"),
}
AXIS_METHODS: Dict[str, Handler] = {
    "Edge": _straight_edge,
    "TwoPoint": _pair("construct.axis.two_points", POINTS, ("a", "b"), "axis through two points"),
    "TwoPlane": _pair("construct.axis.two_planes", PLANES, ("a", "b"), "axis through two planes"),
    "CircularFace": _typed("construct.axis.through_cylinder", {"face": ("face",)}, "axis through a circular face"),
    "PerpendicularAtPoint": _typed("construct.axis.normal_to_face", {"face": PLANES, "point": POINTS},
                                   "axis normal to a face"),
    "NormalToFaceAtPoint": _typed("construct.axis.normal_to_face", {"face": PLANES, "point": POINTS},
                                  "axis normal to a face"),
}
POINT_METHODS: Dict[str, Handler] = {
    "TwoEdges": _pair("construct.point.two_edges", LINES, ("a", "b"), "point through two edges"),
    "ThreePlanes": _pair("construct.point.three_planes", PLANES, ("a", "b", "c"), "point through three planes"),
    "EdgePlane": _typed("construct.point.edge_plane", {"edge": LINES, "plane": PLANES}, "point at an edge and a plane"),
    "Center": _typed("construct.point.center", {"of": ("edge", "face")}, "point at a center"),
    "Point": _typed("construct.point.vertex", {"point": POINTS}, "point at a vertex"),
    "DistanceOnPath": _on_path("point"),
}
FAMILIES = {"plane": PLANE_METHODS, "axis": AXIS_METHODS, "point": POINT_METHODS}


def map_construction(ctx: FeatureContext, family: str, definition: dict) -> List[dict]:
    method = definition.get("method")
    handler = FAMILIES[family].get(method)
    if handler is None:
        raise NotMapped(f"the {method} method of a construction {family} has no mapping (definition "
                        f"{definition.get('type')})", f"construct.{family}.*")
    command, params = handler(ctx, definition, ctx.feature.get("picks", []))
    params["name"] = ctx.feature["name"]
    return [{"command": command, "params": params}]


def map_axis(ctx: FeatureContext) -> List[dict]:
    definition = recorded(ctx)
    if definition is None:
        raise NotMapped("the bundle records no definition of the axis (export it again with the current add-in)",
                        "construct.axis.*")
    return map_construction(ctx, "axis", definition)


def map_point(ctx: FeatureContext) -> List[dict]:
    definition = recorded(ctx)
    if definition is None:
        raise NotMapped("the bundle records no definition of the point (export it again with the current add-in)",
                        "construct.point.*")
    return map_construction(ctx, "point", definition)
