"""Sketch records and parameters that the sketch mapper tests build."""

from fusion2solidcraft.params import ParamMap
from scbundles import IDENTITY, user_param


PMAP = ParamMap([user_param("wall", "2 mm", 0.2, "mm")])


def curve(cid, ctype, geometry, **extra):
    base = {"id": cid, "type": ctype, "construction": False, "reference": False, "geometry": geometry, "projected_from": None}
    base.update(extra)
    return base


def sketch(curves=(), constraints=(), dimensions=(), transform=None, name="Sketch1"):
    return {
        "index": 2,
        "name": name,
        "plane": {"name": "XY"},
        "transform": transform or IDENTITY,
        "curves": list(curves),
        "points": [],
        "constraints": list(constraints),
        "dimensions": list(dimensions),
    }


def nurbs(points, degree):
    n = len(points)
    knots = [0] * (degree + 1) + list(range(1, n - degree)) + [n - degree] * (degree + 1)
    return {"degree": degree, "control_points": points, "knots": knots, "weights": None, "periodic": False, "closed": False}


def commands(steps):
    return [s["command"] for s in steps]


def offset_sketch(with_dimension=True):
    curves = [
        curve("p1", "SketchLine", {"start": [0, 0, 0], "end": [2, 0, 0]}),
        curve("o1", "SketchLine", {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}),
        curve("l9", "SketchLine", {"start": [0, 5, 0], "end": [2, 5, 0]}),
    ]
    constraints = [
        {"type": "OffsetConstraint", "entities": ["p1", "o1"]},
        {"type": "HorizontalConstraint", "entities": ["o1"]},
    ]
    dimensions = (
        [{"type": "SketchOffsetDimension", "entities": ["p1", "o1"], "expression": "wall", "value": 0.2}]
        if with_dimension
        else []
    )
    return sketch(curves, constraints=constraints, dimensions=dimensions)


def loop_offset_sketch(after):
    names = ["a", "b", "c", "d"]
    pts = [[0, 0, 0], [4, 0, 0], [4, 2, 0], [0, 2, 0]]
    curves = [curve(n, "SketchLine", {"start": pts[i], "end": pts[(i + 1) % 4]}) for i, n in enumerate(names)]
    inner = [[0.3, 0.3, 0], [3.7, 0.3, 0], [3.7, 1.7, 0], [0.3, 1.7, 0]]
    curves += [curve("o" + n, "SketchLine", {"start": inner[i], "end": inner[(i + 1) % 4]}) for i, n in enumerate(names)]
    curves += after
    constraints = [
        {"type": "Offset", "entities": names + ["o" + n for n in names]},
        {"type": "Horizontal", "entities": ["oa"]},
    ]
    dimensions = [{"type": "OffsetCurves", "entities": ["a", "oa"], "expression": "3 mm", "value": 0.3}]
    return sketch(curves, constraints=constraints, dimensions=dimensions, name="Loop")


def rectangle(offset_ids=("a", "b", "c")):
    """A 4 x 2 cm rectangle and, for the sides `offset_ids`, a 0.3 cm inner copy of each: an offset of 3 sides."""
    pts = [[0, 0, 0], [4, 0, 0], [4, 2, 0], [0, 2, 0]]
    sides = {n: (pts[i], pts[(i + 1) % 4]) for i, n in enumerate("abcd")}
    inner = {"a": ([0.3, 0.3, 0], [3.7, 0.3, 0]), "b": ([3.7, 0.3, 0], [3.7, 1.7, 0]), "c": ([3.7, 1.7, 0], [0.3, 1.7, 0]),
             "d": ([0.3, 1.7, 0], [0.3, 0.3, 0])}
    if "d" not in offset_ids:
        # The open ends of an offset chain lie square to the ends of the curves it offsets.
        inner["a"] = ([0, 0.3, 0], inner["a"][1])
        inner["c"] = (inner["c"][0], [0, 1.7, 0])
    curves = [curve(n, "SketchLine", {"start": a, "end": b}) for n, (a, b) in sides.items()]
    curves += [curve("o" + n, "SketchLine", {"start": inner[n][0], "end": inner[n][1]}) for n in offset_ids]
    constraints = [{"type": "Offset", "entities": list(offset_ids) + ["o" + n for n in offset_ids]}]
    dimensions = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    return sketch(curves, constraints=constraints, dimensions=dimensions, name="Open")


def offset_params(steps):
    return [s["params"] for s in steps if s["command"] == "sketch.offset"]


def two_loops(names=("a", "b", "c", "d")):
    """A square and, for each of two more squares, an inner copy: the shape of a Fusion sketch with two offsets."""
    curves, constraints = [], []
    for k, (x0, offset) in enumerate(((0, 0.3), (10, 0.5))):
        pts = [[x0, 0, 0], [x0 + 4, 0, 0], [x0 + 4, 2, 0], [x0, 2, 0]]
        inner = [[x0 + offset, offset, 0], [x0 + 4 - offset, offset, 0], [x0 + 4 - offset, 2 - offset, 0], [x0 + offset, 2 - offset, 0]]
        outer_ids = [f"{n}{k}" for n in names]
        inner_ids = [f"o{n}{k}" for n in names]
        curves += [curve(i, "SketchLine", {"start": pts[j], "end": pts[(j + 1) % 4]}) for j, i in enumerate(outer_ids)]
        curves += [curve(i, "SketchLine", {"start": inner[j], "end": inner[(j + 1) % 4]}) for j, i in enumerate(inner_ids)]
        constraints.append({"type": "Offset", "entities": outer_ids + inner_ids})
    return curves, constraints


def one_of_each_curve():
    """A line, an arc, a circle, an ellipse and a fitted spline, with the ids a to e."""
    return [
        curve("a", "SketchLine", {"start": [0, 0, 0], "end": [1.5, 0, 0]}),
        curve("b", "SketchArc", {"center": [0, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0], "normal": [0, 0, 1]}),
        curve("c", "SketchCircle", {"center": [2, 3, 0], "radius": 0.25}),
        curve("d", "SketchEllipse", {"center": [1, 1, 0], "major_axis": [1, 0, 0], "major_radius": 0.5, "minor_radius": 0.2}),
        curve("e", "SketchFittedSpline", nurbs([[0, 1, 0], [0.5, 1.2, 0], [1, 1, 0]], 2)),
    ]
