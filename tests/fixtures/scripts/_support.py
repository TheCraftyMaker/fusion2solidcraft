"""Shared helpers of the fixture scripts. They run inside Fusion's Python, through tests/fixtures/export_all.py.

These helpers build geometry and features. _runner.py runs a fixture and exports it."""
from typing import NamedTuple, Optional

import adsk.core
import adsk.fusion


class Size(NamedTuple):
    """A length in cm, and the expression that a dimension of the sketch follows when there is one."""

    cm: float
    expression: Optional[str] = None


class Rect(NamedTuple):
    """An axis-aligned rectangle: its lower left corner in cm and its sizes."""

    x0: float = 0.0
    y0: float = 0.0
    width: Size = Size(2.0, "w")
    height: Size = Size(1.0, "h")


def mm(value):
    return adsk.core.ValueInput.createByString("%s mm" % value)


def expr(text):
    return adsk.core.ValueInput.createByString(text)


def pt(x, y, z=0.0):
    return adsk.core.Point3D.create(x, y, z)


def user_parameter(design, name, expression, units="mm"):
    return design.userParameters.add(name, expr(expression), units, "")


def drive(dimension, expression):
    """Makes a sketch dimension follow a parameter expression."""
    dimension.parameter.expression = expression
    return dimension


def corner_rectangle(sketch, rect, anchor=None):
    """Axis-aligned rectangle `rect`. Its dimensions follow the expressions of its sizes when given.

    With anchor set to the origin point, the lower left corner is fixed to it and the sketch is fully constrained."""
    x0, y0, width, height = rect.x0, rect.y0, rect.width.cm, rect.height.cm
    lines = sketch.sketchCurves.sketchLines
    rect_lines = lines.addTwoPointRectangle(pt(x0, y0), pt(x0 + width, y0 + height))
    bottom, right = rect_lines.item(0), rect_lines.item(1)
    if anchor is not None:
        sketch.geometricConstraints.addCoincident(bottom.startSketchPoint, anchor)
    dims = sketch.sketchDimensions
    w = dims.addDistanceDimension(bottom.startSketchPoint, bottom.endSketchPoint,
                                  adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation,
                                  pt(x0 + width / 2, y0 - 0.5))
    h = dims.addDistanceDimension(right.startSketchPoint, right.endSketchPoint,
                                  adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,
                                  pt(x0 + width + 0.5, y0 + height / 2))
    if rect.width.expression:
        drive(w, rect.width.expression)
    if rect.height.expression:
        drive(h, rect.height.expression)
    return rect_lines


def circle(sketch, cx, cy, radius, diameter_expr=None):
    c = sketch.sketchCurves.sketchCircles.addByCenterRadius(pt(cx, cy), radius)
    d = sketch.sketchDimensions.addDiameterDimension(c, pt(cx + radius * 2, cy + radius * 2))
    if diameter_expr:
        drive(d, diameter_expr)
    return c


def extrude(comp, profile, operation, extent, distance_expr, **kw):
    """One extrude. extent is 'one', 'symmetric' or 'two'. kw: second (expression for two sides), bodies."""
    inp = comp.features.extrudeFeatures.createInput(profile, operation)
    dist = expr(distance_expr)
    if extent == "one":
        inp.setDistanceExtent(False, dist)
    elif extent == "symmetric":
        inp.setSymmetricExtent(dist, kw.get("full_length", True))
    elif extent == "two":
        inp.setTwoSidesDistanceExtent(dist, expr(kw["second"]))
    if kw.get("bodies"):
        inp.participantBodies = kw["bodies"]
    return comp.features.extrudeFeatures.add(inp)


def block(design, rect=Rect(), depth="d", anchor=False):
    """A new box body on the XY plane, sized by the expressions of `rect` and `depth`. Returns the extrude feature."""
    root = design.rootComponent
    sk = root.sketches.add(root.xYConstructionPlane)
    corner_rectangle(sk, rect, sk.originPoint if anchor else None)
    return extrude(root, sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one", depth)


def standard_parameters(design):
    for name, value in (("w", "20"), ("h", "10"), ("d", "10")):
        user_parameter(design, name, value)


def collection(items):
    coll = adsk.core.ObjectCollection.create()
    for item in items:
        coll.add(item)
    return coll


def face_at(body, axis, side):
    """The planar face of a body that lies furthest along axis ('x', 'y' or 'z') on side 'max' or 'min'."""
    faces = [f for f in body.faces if f.geometry.objectType == "adsk::core::Plane"]
    key = lambda f: getattr(f.pointOnFace, axis)  # noqa: E731
    return max(faces, key=key) if side == "max" else min(faces, key=key)


def vertical_edges(body):
    """Edges of a body that run along Z."""
    found = []
    for e in body.edges:
        a, b = e.startVertex.geometry, e.endVertex.geometry
        if abs(a.x - b.x) < 1e-9 and abs(a.y - b.y) < 1e-9 and abs(a.z - b.z) > 1e-9:
            found.append(e)
    return found


def edge_along(body, axis, **at):
    """The edge of a body that runs along `axis` ('x', 'y' or 'z') at the given cm coordinates of the other two axes,
    for example edge_along(body, "x", y=0.0, z=1.0)."""
    others = [a for a in "xyz" if a != axis]
    for e in body.edges:
        a, b = e.startVertex.geometry, e.endVertex.geometry
        if abs(getattr(a, axis) - getattr(b, axis)) < 1e-9:
            continue
        if all(abs(getattr(a, o) - at[o]) < 1e-9 and abs(getattr(b, o) - at[o]) < 1e-9 for o in others):
            return e
    raise ValueError("no edge along %s at %s" % (axis, at))
