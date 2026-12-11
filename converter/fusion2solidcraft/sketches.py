"""Sketches: one bundle sketch record becomes the SolidCraft steps that draw, constrain and dimension it.

The record shape is defined in schema/sketch.schema.json. A curve whose `projected_from` is null, or that SolidCraft cannot
project, is drawn and fixed.
"""

from __future__ import annotations

import math
import re
from typing import Callable, Collection, Dict, List, Mapping, Optional, Set, Tuple

from .params import ParamMap
from .report import FEATURE_NOT_SUPPORTED, SKETCH_CONSTRAINT_DROPPED, Loss
from .units import cm_to_mm, is_formula, point_mm, rad_to_deg

Step = Dict[str, object]
BodyName = Callable[[str], Optional[str]]

_SAFE = re.compile(r"[^A-Za-z0-9_]")
_OFFSET_DIMENSIONS = ("offset", "offsetcurves")
_LENGTH_DIMENSIONS = ("diameter", "radius", "radial", "linear", "offset", "offsetcurves", "horizontal", "vertical", "aligned", "distance")


def _norm(name: str) -> str:
    text = name.lower().replace("_", "").replace("-", "").replace(" ", "")
    if text.startswith("sketch"):
        text = text[len("sketch"):]
    if text.endswith("constraint"):
        text = text[: -len("constraint")]
    if text.endswith("dimension"):
        text = text[: -len("dimension")]
    return text


def _curve_kind(curve: dict) -> Optional[str]:
    """The SolidCraft id letter for a curve, or None when it has no mapping."""
    norm_type = _norm(curve["type"])
    fixed = {"line": "l", "arc": "a", "circle": "c", "ellipse": "e"}
    if norm_type in fixed:
        return fixed[norm_type]
    if norm_type == "ellipticalarc":
        return "s"
    g = curve["geometry"]
    if norm_type == "text" or "control_points" not in g or "knots" not in g:
        return None
    weights = g.get("weights")
    rational = bool(weights) and any(abs(w - 1.0) > 1e-12 for w in weights)
    if g.get("periodic") or (rational and g.get("degree") != 2):
        return None
    return "s"


def _xy(p) -> List[float]:
    return point_mm(list(p)[:2])


_FULL_TURN_TOL = 1e-6  # rad: a sweep this close to 2 pi is a full ellipse that the recorded angles rounded


def _ellipse_place(g: dict) -> Callable[[float, float], List[float]]:
    """The map from a point (x, y) of the unit circle to the ellipse in cm. The angles run from the major axis,
    counterclockwise about `normal`."""
    cx, cy = g["center"][0], g["center"][1]
    ux, uy = g["major_axis"][0], g["major_axis"][1]
    length = math.hypot(ux, uy) or 1.0
    ux, uy = ux / length, uy / length
    side = -1.0 if (g.get("normal") or [0, 0, 1])[2] < 0 else 1.0
    vx, vy = -uy * side, ux * side
    a, b = g["major_radius"], g["minor_radius"]

    def place(x: float, y: float) -> List[float]:
        return [cx + a * x * ux + b * y * vx, cy + a * x * uy + b * y * vy]

    return place


def _arc_sweep(g: dict) -> Tuple[float, float]:
    """The start angle and the sweep (0 to 2 pi) of an elliptical arc in radians."""
    start = g["start_angle"]
    sweep = g["end_angle"] - start
    if abs(sweep - 2 * math.pi) <= _FULL_TURN_TOL:
        sweep = 2 * math.pi
    elif sweep < 1e-9 or sweep > 2 * math.pi:
        sweep = sweep % (2 * math.pi) or 2 * math.pi
    return start, sweep


def _elliptical_arc(g: dict) -> Tuple[List[List[float]], List[float], List[float]]:
    """Control points (cm), knots and weights of an elliptical arc as an exact rational quadratic B-spline.

    The angles run from the major axis, counterclockwise about `normal`. The sweep splits into spans of at most 90 degrees.
    Each span has the circle's quadratic control points on the unit circle, with the middle weight cos(span / 2), and is
    then scaled by the radii and placed on the major and minor axes.
    """
    place = _ellipse_place(g)
    start, sweep = _arc_sweep(g)
    spans = max(1, math.ceil(sweep / (math.pi / 2) - 1e-9))
    step = sweep / spans
    weight = math.cos(step / 2)
    points = [place(math.cos(start), math.sin(start))]
    weights = [1.0]
    for i in range(spans):
        mid = start + (i + 0.5) * step
        end = start + (i + 1) * step
        points.append(place(math.cos(mid) / weight, math.sin(mid) / weight))
        points.append(place(math.cos(end), math.sin(end)))
        weights += [weight, 1.0]
    knots = [0.0] * 3 + [float(k) for i in range(1, spans) for k in (i, i)] + [float(spans)] * 3
    return points, knots, weights


def _plane(sketch: dict) -> dict:
    t = sketch.get("transform") or []
    if len(t) == 16:
        # Matrix3D as a row-major array: the columns are the sketch x axis, y axis and origin.
        return {
            "origin": point_mm([t[3], t[7], t[11]]),
            "x_dir": [t[0], t[4], t[8]],
            "y_dir": [t[1], t[5], t[9]],
        }
    raise ValueError(f"sketch {sketch.get('name')!r} has no 16-number transform")


def _sample(curve: dict, kind: str) -> List[float]:
    """A point on the curve, to tell sketch.offset which side to offset to."""
    g = curve["geometry"]
    if kind == "l":
        a, b = g["start"], g["end"]
        return _xy([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])
    if kind == "c":
        c = g["center"]
        return _xy([c[0] + g["radius"], c[1]])
    if kind == "a":
        c, s, e = g["center"], g["start"], g["end"]
        a0 = math.atan2(s[1] - c[1], s[0] - c[0])
        a1 = math.atan2(e[1] - c[1], e[0] - c[0])
        clockwise = (g.get("normal") or [0, 0, 1])[2] < 0
        sweep = (a0 - a1) % (2 * math.pi) if clockwise else (a1 - a0) % (2 * math.pi)
        mid = a0 + (-sweep if clockwise else sweep) / 2
        r = math.hypot(s[0] - c[0], s[1] - c[1])
        return _xy([c[0] + r * math.cos(mid), c[1] + r * math.sin(mid)])
    if kind == "e":
        return _xy(_ellipse_place(g)(1.0, 0.0))
    if _norm(curve["type"]) == "ellipticalarc":
        start, sweep = _arc_sweep(g)
        mid = start + sweep / 2
        return _xy(_ellipse_place(g)(math.cos(mid), math.sin(mid)))
    pts = g.get("fit_points") or g.get("control_points") or [g.get("center", [0, 0])]
    return _xy(pts[len(pts) // 2])


_TOL = 1e-3  # cm: the spacing and extent tolerance of the offset geometry checks


def _sub3(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot3(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _spacing(parent: dict, child: dict) -> Optional[float]:
    """The recorded distance from a parent curve to its offset child in cm, or None when the pair is not a pair of parallel
    lines or concentric circles or arcs, which are the only ones that this check can measure."""
    pk, ck = _norm(parent["type"]), _norm(child["type"])
    pg, cg = parent["geometry"], child["geometry"]
    if pk == ck == "line":
        d = _sub3(pg["end"], pg["start"])
        n2 = _dot3(d, d)
        if n2 == 0:
            return None
        e = _sub3(cg["end"], cg["start"])
        if abs(_dot3(d, e)) < (1 - 1e-6) * math.sqrt(n2 * _dot3(e, e) or 1.0):
            return None  # not parallel
        w = _sub3(cg["start"], pg["start"])
        k = _dot3(w, d) / n2
        return math.sqrt(max(_dot3(w, w) - k * k * n2, 0.0))
    if pk == ck and pk in ("circle", "arc") and "radius" in pg and "radius" in cg:
        if math.dist(pg["center"], cg["center"]) > _TOL:
            return None
        return abs(pg["radius"] - cg["radius"])
    return None


def _same_extent(parent: dict, child: dict) -> bool:
    """False when the child is a line whose ends lie elsewhere along the parent's direction: Fusion trimmed it, and
    sketch.offset would keep the parent's extent."""
    if _norm(parent["type"]) != "line" or _norm(child["type"]) != "line":
        return True
    pg, cg = parent["geometry"], child["geometry"]
    d = _sub3(pg["end"], pg["start"])
    length = math.sqrt(_dot3(d, d))
    if length == 0:
        return True
    u = [x / length for x in d]
    a = _dot3(_sub3(cg["start"], pg["start"]), u)
    b = _dot3(_sub3(cg["end"], pg["start"]), u)
    return (abs(a) < _TOL and abs(b - length) < _TOL) or (abs(b) < _TOL and abs(a - length) < _TOL)


def _ends(curve: dict) -> Optional[List[list]]:
    """The end points of a curve in cm: none for a curve that closes on itself, and None when they are not known."""
    kind = _norm(curve["type"])
    g = curve["geometry"]
    if kind in ("circle", "ellipse"):
        return []
    if "start" in g and "end" in g:
        ends = [g["start"], g["end"]]
    elif g.get("control_points"):
        ends = [g["control_points"][0], g["control_points"][-1]]
    else:
        return None
    return [] if math.dist(ends[0], ends[1]) < _TOL else ends


def _closed_loop(curves: List[dict]) -> bool:
    """True when the curves close up on their own: each end of each one meets an end of another one."""
    points = []
    for i, curve in enumerate(curves):
        ends = _ends(curve)
        if ends is None:
            return False
        points += [(i, e) for e in ends]
    return all(any(j != i and math.dist(p, q) < _TOL for j, q in points) for i, p in points)


OffsetKey = Tuple[Tuple[str, ...], object, Tuple[float, ...]]


def offset_key(params: dict) -> OffsetKey:
    """The key of a sketch.offset step: its parent curve ids, its distance and its side point. Two offsets of the same
    curves have different keys when their distance or side differs."""
    return tuple(params["curves"]), params["distance"], tuple(params["side"])


class _Offset:
    def __init__(self, parents: List[str], children: List[str], distance: dict, distance_index: int):
        self.parents, self.children = parents, children
        self.distance, self.distance_index = distance, distance_index
        self.tried = False
        self.ok = False
        self.reason = "its curves did not map"


class _Builder:
    def __init__(
        self,
        index: int,
        sketch: dict,
        params: ParamMap,
        body_name: Optional[BodyName] = None,
        refused_offsets: Collection[OffsetKey] = (),
        offset_counts: Optional[Dict[OffsetKey, int]] = None,
    ):
        self.index, self.sketch, self.params, self.body_name = index, sketch, params, body_name
        self.refused_offsets = refused_offsets
        self.offset_counts = offset_counts if offset_counts is not None else {}
        self.steps: List[Step] = []
        self.losses: List[Loss] = []
        self.ids: Dict[str, str] = {}
        self.point_ids: Set[str] = set()
        self.projected_ids: Set[str] = set()
        self.counters = {"l": 0, "c": 0, "a": 0, "e": 0, "s": 0}
        self.unsure: Set[str] = set()
        self.projected: Set[Tuple[str, Tuple[float, ...]]] = set()
        self.curves = {c["id"]: c for c in sketch["curves"]}
        self.used_dimensions: Set[int] = set()
        self.offsets = self._find_offsets()
        self.offset_of = {child: off for off in self.offsets.values() for child in off.children}

    def loss(self, code: str, message: str, suggestion: Optional[str] = None) -> None:
        self.losses.append(Loss(code, self.index, message, suggestion))

    def _find_offsets(self) -> Dict[int, _Offset]:
        """Pair each Offset constraint with its distance dimension. A dimension that lists a parent and a child curve
        names its constraint. Fusion writes an OffsetCurves dimension with no entities: such dimensions drive the
        constraints that no listed dimension names, in order, and only when there are as many of one as of the other."""
        found: Dict[int, _Offset] = {}
        offset_dims = [(di, d) for di, d in enumerate(self.sketch["dimensions"]) if _norm(d["type"]) in _OFFSET_DIMENSIONS]
        constraints = [(ci, c) for ci, c in enumerate(self.sketch["constraints"]) if _norm(c["type"]) == "offset"]
        for ci, con in constraints:
            ents = con["entities"]
            for di, dim in offset_dims:
                d = dim["entities"]
                if len(d) >= 2 and d[0] in ents and d[1] in ents:
                    # The dimension lists [parent, first child]; a dimension that lists every curve splits them in half.
                    cut = ents.index(d[1]) if len(d) == 2 else len(ents) // 2
                    if cut > 0:
                        found[ci] = _Offset(ents[:cut], ents[cut:], dim, di)
                    break
        unpaired = [(ci, c["entities"]) for ci, c in constraints if ci not in found]
        free = [(di, d) for di, d in offset_dims if not d["entities"]]
        if len(unpaired) == len(free):
            for (ci, ents), (di, dim) in zip(unpaired, free):
                if len(ents) >= 2 and len(ents) % 2 == 0:
                    off = _Offset(ents[: len(ents) // 2], ents[len(ents) // 2:], dim, di)
                    if self._spacing_matches(off):
                        found[ci] = off
        return found

    def _spacing_matches(self, off: _Offset) -> bool:
        """True unless a child's spacing to its nearest measurable parent differs from the dimension value. The order
        pairing of an OffsetCurves dimension with no entities is only a guess, and a wrong pair gives a wrong distance."""
        value = off.distance.get("value")
        if value is None:
            return True
        parents = [self.curves[p] for p in off.parents if p in self.curves]
        for child in (self.curves[c] for c in off.children if c in self.curves):
            spacings = [s for s in (_spacing(p, child) for p in parents) if s is not None]
            if spacings and abs(min(spacings) - abs(value)) > _TOL:
                return False
        return True

    def build(self) -> None:
        sketch = self.sketch
        self.steps.append(
            {"command": "sketch.create", "params": {"plane": _plane(sketch), "name": sketch["name"]}}
        )
        for curve in sketch["curves"]:
            self._curve(curve)
        for point in sketch["points"]:
            self._point(point)
        for ci, con in enumerate(sketch["constraints"]):
            self._constraint(ci, con)
        for di, dim in enumerate(sketch["dimensions"]):
            if di not in self.used_dimensions:
                self._dimension(dim)
        self.steps.append({"command": "sketch.finish", "params": {}})

    def _next_id(self, kind: str) -> Optional[str]:
        """The id that SolidCraft gives the next curve of this kind, or None when earlier steps made that count unknown."""
        if kind in self.unsure:
            return None
        self.counters[kind] += 1
        return f"{kind}{self.counters[kind]}"

    def _curve(self, curve: dict) -> None:
        off = self.offset_of.get(curve["id"])
        if off is not None:
            if not off.tried:
                off.tried = True
                reason = self._offset(off)
                off.ok = reason is None
                if reason is not None:
                    off.reason = reason
            if off.ok:
                return
        kind = _curve_kind(curve)
        if kind is None:
            self.loss(
                FEATURE_NOT_SUPPORTED,
                f"sketch curve {curve['id']} has type {curve['type']}, which has no SolidCraft sketch command",
                "Check the features that use this sketch.",
            )
            return
        construction = bool(curve.get("construction"))
        source = curve.get("projected_from")
        ref = _project_ref(source, self.body_name)
        key = ("edge", tuple(ref["edge"])) if ref is not None else None
        if ref is not None and key not in self.projected:
            self.projected.add(key)
            params: Dict[str, object] = {"ref": ref}
            if construction:
                params["construction"] = True
            self.steps.append({"command": "sketch.project", "params": params})
            self._register(curve["id"], self._next_id(kind))
            self.projected_ids.add(curve["id"])
            return
        sid = self._draw(curve, kind, construction)
        self._register(curve["id"], sid)
        if sid is not None and (curve.get("reference") or source is not None):
            self.steps.append(
                {"command": "sketch.constraint.fix", "params": {"entities": [sid], "fixed": True}}
            )

    def _register(self, fusion_id: str, sc_id: Optional[str]) -> None:
        if sc_id is not None:
            self.ids[fusion_id] = sc_id

    def _draw(self, curve: dict, kind: str, construction: bool) -> Optional[str]:
        g = curve["geometry"]
        params: Dict[str, object] = {}
        if kind == "l":
            sid = "f_" + _SAFE.sub("_", curve["id"])
            cmd = "sketch.line"
            params = {"points": [_xy(g["start"]), _xy(g["end"])], "ids": sid, "connect": False}
        elif kind == "a":
            sid = "f_" + _SAFE.sub("_", curve["id"])
            cmd = "sketch.arc.center_point"
            params = {"center": _xy(g["center"]), "start": _xy(g["start"]), "end": _xy(g["end"]), "id": sid, "connect": False}
            if (g.get("normal") or [0, 0, 1])[2] < 0:
                params["clockwise"] = True
        else:
            sid = self._next_id(kind)
            if kind == "c":
                cmd = "sketch.circle.center"
                params = {"center": _xy(g["center"]), "radius": cm_to_mm(g["radius"])}
            elif kind == "e":
                cmd = "sketch.ellipse"
                c, v = g["center"], g["major_axis"]
                length = math.hypot(v[0], v[1]) or 1.0
                major = [c[0] + v[0] / length * g["major_radius"], c[1] + v[1] / length * g["major_radius"]]
                params = {
                    "center": _xy(c),
                    "major": _xy(major),
                    "minor_radius": cm_to_mm(g["minor_radius"]),
                    "axes": False,
                }
            elif _norm(curve["type"]) == "ellipticalarc":
                cmd = "sketch.spline.control_knots"
                points, knots, weights = _elliptical_arc(g)
                params = {"points": [_xy(p) for p in points], "degree": 2, "knots": knots, "weights": weights}
            else:
                cmd = "sketch.spline.control_knots"
                params = {"points": [_xy(p) for p in g["control_points"]], "degree": g["degree"], "knots": g["knots"]}
                if g.get("weights"):
                    params["weights"] = g["weights"]
        if construction:
            params["construction"] = True
        self.steps.append({"command": cmd, "params": params})
        return sid

    def _point(self, point: dict) -> None:
        sid = "f_" + _SAFE.sub("_", point["id"])
        self.steps.append(
            {"command": "sketch.point", "params": {"point": _xy(point["geometry"]), "id": sid, "connect": False}}
        )
        self.ids[point["id"]] = sid
        self.point_ids.add(point["id"])

    def _offset(self, off: _Offset) -> Optional[str]:
        """Add the sketch.offset step for `off` and return None, or return why the curves are drawn as recorded."""
        parents = [self.ids.get(p) for p in off.parents]
        if any(p is None for p in parents):
            return "a parent curve was not drawn"
        kinds = [_curve_kind(self.curves[c]) for c in off.children if c in self.curves]
        if len(kinds) != len(off.children) or None in kinds:
            return "an offset curve has no SolidCraft sketch command"
        distance = self._dimension_value(off.distance)
        if distance is None:
            return "the distance has no value"
        if self._trimmed(off):
            return "Fusion trimmed the offset curve"
        params = self._offset_params(off, parents, distance, kinds[0])
        key = offset_key(params)
        if key in self.refused_offsets:
            return self._refusal(key)
        self.steps.append({"command": "sketch.offset", "params": params})
        self.offset_counts[key] = len(off.children)
        self._register_offset(off, kinds)
        return None

    def _trimmed(self, off: _Offset) -> bool:
        """True when the single offset curve does not span its parent, because Fusion trimmed it."""
        parent, child = self.curves.get(off.parents[0]), self.curves.get(off.children[0])
        return len(off.parents) == 1 and bool(parent) and bool(child) and not _same_extent(parent, child)

    def _offset_params(self, off: _Offset, parents: List[str], distance, first_kind: str) -> Dict[str, object]:
        first = self.curves[off.children[0]]
        params: Dict[str, object] = {"curves": parents, "distance": distance, "side": _sample(first, first_kind)}
        if len(off.parents) == 1 or not _closed_loop([self.curves[p] for p in off.parents if p in self.curves]):
            # Without this SolidCraft offsets the whole chain that the curves touch, and Fusion offsets only these.
            params["chain"] = False
        return params

    def _refusal(self, key: OffsetKey) -> str:
        if isinstance(self.refused_offsets, Mapping):
            return self.refused_offsets[key]
        return "SolidCraft refused the offset"

    def _register_offset(self, off: _Offset, kinds: List[str]) -> None:
        if len(off.parents) == 1 and len(off.children) == 1:
            self._register(off.children[0], self._next_id(kinds[0]))
        else:
            # A chain or loop can give SolidCraft other curves than Fusion's children, so the child ids stay unknown
            # and so does every later id of the kinds that the offset may have made.
            self.unsure |= {"l", "a"} | set(kinds)
        self.used_dimensions.add(off.distance_index)

    def _ref(self, entity: str) -> Optional[Tuple[str, bool]]:
        """The SolidCraft reference of a bundle entity, and whether it names a point."""
        if entity == "origin" and entity not in self.ids:
            return "origin", True
        base, dot, tail = entity.partition(".")
        sid = self.ids.get(base)
        if sid is None:
            return None
        if dot and tail == "center" and sid.startswith("s") and _norm(self.curves[base]["type"]) == "ellipticalarc":
            return None  # the spline that draws an elliptical arc has no center point
        if dot:
            return f"{sid}.{tail}", True
        return sid, base in self.point_ids

    def _refs(self, entities: List[str]) -> Optional[List[Tuple[str, bool]]]:
        refs = [self._ref(e) for e in entities]
        return None if any(r is None for r in refs) else refs  # type: ignore[return-value]

    def _constraint(self, ci: int, con: dict) -> None:
        norm = _norm(con["type"])
        ents = con["entities"]
        if norm == "offset":
            off = self.offsets.get(ci)
            if off is None:
                self._drop(con, "the offset has no distance dimension that can be told from the others")
            elif not off.ok:
                self._drop_offset(con, off)
            return
        refs = self._refs(ents)
        if refs is None:
            self._drop(con, "an entity is not in the sketch")
            return
        names = [r[0] for r in refs]
        step = self._constraint_step(norm, refs, names)
        if step is None:
            self._drop(con, "SolidCraft has no matching constraint")
        else:
            self.steps.append(step)

    def _constraint_step(self, norm: str, refs: List[Tuple[str, bool]], names: List[str]) -> Optional[Step]:
        n = len(names)
        if norm in ("horizontal", "vertical"):
            return _axis_constraint(norm, refs, names)
        if norm in _PAIR_CONSTRAINTS:
            return _pair_constraint(norm, names)
        if norm == "equal":
            return _equal_constraint(names)
        if norm == "symmetry" and n == 3:
            return _cmd("sketch.constraint.symmetry", {"a": names[0], "b": names[1], "line": names[2]})
        if norm == "fix" and n >= 1:
            return _cmd("sketch.constraint.fix", {"entities": names, "fixed": True})
        return None

    def _drop_offset(self, con: dict, off: _Offset) -> None:
        """One loss for an offset that is drawn as recorded: it names the constraint and the distance dimension. A
        dimension that lists its curves is still mapped as a plain dimension, so only one without entities goes here."""
        dim = off.distance
        silent = not dim["entities"]
        if silent:
            self.used_dimensions.add(off.distance_index)
        tail = f" and its {dim['type']} dimension {dim['expression']} were" if silent else " was"
        self.loss(
            SKETCH_CONSTRAINT_DROPPED,
            f"sketch constraint {con['type']} on {', '.join(con['entities'])}{tail} not mapped: {off.reason}; "
            "its curves are drawn as Fusion recorded them",
            "Add the offset in SolidCraft if the sketch must stay constrained.",
        )

    def _drop(self, con: dict, why: str) -> None:
        self.loss(
            SKETCH_CONSTRAINT_DROPPED,
            f"sketch constraint {con['type']} on {', '.join(con['entities'])} was not mapped: {why}",
            "Add the constraint in SolidCraft if the sketch must stay constrained.",
        )

    def _dimension_value(self, dim: dict) -> Optional[object]:
        expr = dim["expression"].strip()
        norm = _norm(dim["type"])
        if is_formula(expr):
            if "value" not in dim:
                return None
            if norm in ("angular", "angle"):
                return f"{rad_to_deg(dim['value'])} deg"
            if norm in _LENGTH_DIMENSIONS:
                return f"{cm_to_mm(dim['value'])} mm"
            return None
        return self.params.convert(expr)

    def _dimension(self, dim: dict) -> None:
        norm = _norm(dim["type"])
        kinds = {
            "diameter": "diameter",
            "radius": "radius",
            "radial": "radius",
            "angular": "angle",
            "angle": "angle",
            "horizontal": "horizontal",
            "vertical": "vertical",
            "linear": "auto",
            "aligned": "auto",
            "offset": "auto",
            "offsetcurves": "auto",
            "distance": "auto",
        }
        refs = self._refs(dim["entities"]) if dim["entities"] else None
        value = self._dimension_value(dim) if norm in kinds else None
        if norm not in kinds or refs is None or value is None:
            self.loss(
                SKETCH_CONSTRAINT_DROPPED,
                f"sketch dimension {dim['type']} on {', '.join(dim['entities']) or 'no entity'} was not mapped",
                "Add the dimension in SolidCraft if the sketch must stay dimensioned.",
            )
            return
        params: Dict[str, object] = {"entities": [r[0] for r in refs], "value": value}
        if kinds[norm] != "auto":
            params["type"] = kinds[norm]
        self.steps.append({"command": "sketch.dimension", "params": params})


def _cmd(command: str, params: dict) -> Step:
    return {"command": command, "params": params}


_PAIR_CONSTRAINTS = {
    "coincident": "coincident",
    "perpendicular": "perpendicular",
    "parallel": "parallel",
    "tangent": "tangent",
    "smooth": "tangent",
    "concentric": "concentric",
    "collinear": "collinear",
    "midpoint": "midpoint",
}


def _axis_constraint(norm: str, refs: List[Tuple[str, bool]], names: List[str]) -> Optional[Step]:
    """A horizontal or vertical constraint on one line or on two points."""
    if len(names) == 1 and not refs[0][1]:
        return _cmd("sketch.constraint." + norm, {"line": names[0]})
    if len(names) == 2 and all(r[1] for r in refs):
        return _cmd("sketch.constraint." + norm, {"points": names})
    return None


def _pair_constraint(norm: str, names: List[str]) -> Optional[Step]:
    if len(names) != 2:
        return None
    return _cmd("sketch.constraint." + _PAIR_CONSTRAINTS[norm], {"a": names[0], "b": names[1]})


def _equal_constraint(names: List[str]) -> Optional[Step]:
    if len(names) < 2:
        return None
    if len(names) == 2:
        return _cmd("sketch.constraint.equal", {"a": names[0], "b": names[1]})
    return _cmd("sketch.constraint.equal", {"curves": names})


def _project_ref(source, body_name: Optional[BodyName] = None) -> Optional[dict]:
    """The sketch.project reference for an edge source, whose projection is one curve. A face or vertex source gives several
    curves or a point, so those curves are drawn and fixed. The body token is not a SolidCraft body name: `body_name` maps it,
    and the reference then names the body, which SolidCraft needs when the edge lies on more than one body."""
    if not isinstance(source, dict) or source.get("kind") != "edge":
        return None
    point = source.get("point")
    if not isinstance(point, (list, tuple)) or len(point) != 3:
        return None
    ref: Dict[str, object] = {source["kind"]: point_mm(list(point))}
    body = body_name(source["body"]) if body_name is not None and source.get("body") else None
    if body is not None:
        ref["body"] = body
    return ref


def sketch_build(
    index: int,
    sketch: dict,
    params: ParamMap,
    body_name: Optional[BodyName] = None,
    refused_offsets: Collection[OffsetKey] = (),
    offset_counts: Optional[Dict[OffsetKey, int]] = None,
) -> Tuple[List[Step], List[Loss], Dict[str, str]]:
    """Steps that build one sketch, the losses of what they leave out, and the map from the Fusion id of each curve to the
    curve id that SolidCraft gives it. The map leaves out a curve whose SolidCraft id is not known (an offset of a chain made
    it) and every projected curve, whose numbering is not checked. The sketch always maps. `body_name` gives the SolidCraft
    name of a Fusion body token, or None for a body that SolidCraft does not have. An offset whose `offset_key` is in
    `refused_offsets` is not made: its curves are drawn as they are, and a mapping from that key to a reason puts the reason
    into the loss. `offset_counts`, when given, receives the number of curves that Fusion recorded for each offset step, by
    its `offset_key`."""
    builder = _Builder(index, sketch, params, body_name, refused_offsets, offset_counts)
    builder.build()
    return builder.steps, builder.losses, {k: v for k, v in builder.ids.items() if k in builder.curves and k not in builder.projected_ids}


def sketch_steps(
    index: int,
    sketch: dict,
    params: ParamMap,
    body_name: Optional[BodyName] = None,
    refused_offsets: Collection[OffsetKey] = (),
) -> Tuple[List[Step], List[Loss]]:
    """`sketch_build` without the curve map."""
    steps, losses, _ = sketch_build(index, sketch, params, body_name, refused_offsets)
    return steps, losses
