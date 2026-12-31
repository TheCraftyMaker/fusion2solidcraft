"""Horizontal and vertical points constraints, and the ellipse, concentric, tangent distance, linear diameter and driven
dimensions."""
import _runner as r
import _sketch as k
import _support as s
from _support import adsk

NAME = "sketch_dimensions"
Orientation = adsk.fusion.DimensionOrientations


def _circle(sk, x, y, radius):
    return sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(x, y), radius)


def _points(design):
    sk = k.new_sketch(design, "Points")
    a, b, c = (_circle(sk, x, y, 0.3) for x, y in ((0, 0), (2, 0), (2, 1.5)))
    gc = sk.geometricConstraints
    gc.addHorizontalPoints(a.centerSketchPoint, b.centerSketchPoint)
    gc.addVerticalPoints(b.centerSketchPoint, c.centerSketchPoint)
    k.raise_region(design, sk)


def _round(design):
    sk = k.new_sketch(design, "Round")
    dims = sk.sketchDimensions
    ellipse = sk.sketchCurves.sketchEllipses.add(s.pt(6, 0), s.pt(7.5, 0), s.pt(6, 0.8))
    s.drive(dims.addEllipseMajorRadiusDimension(ellipse, s.pt(7, 1)), "major")
    s.drive(dims.addEllipseMinorRadiusDimension(ellipse, s.pt(6.2, 1.2)), "major / 2")
    inner, outer = _circle(sk, 10, 0, 0.5), _circle(sk, 10, 0, 1.0)
    sk.geometricConstraints.addConcentric(inner, outer)
    dims.addDiameterDimension(inner, s.pt(10.2, 0.2))
    s.drive(dims.addConcentricCircleDimension(inner, outer, s.pt(11, 1)), "ring")
    k.raise_region(design, sk)


def _tangent(design):
    sk = k.new_sketch(design, "Tangent")
    dims = sk.sketchDimensions
    wall = k.polyline(sk, (0, 4), (0, 7))[0]
    near, far = _circle(sk, 2, 5, 0.5), _circle(sk, 5, 5, 0.5)
    s.drive(dims.addTangentDistanceDimension(wall, True, near, True, s.pt(1, 4)), "gap")
    dims.addTangentDistanceDimension(wall, False, far, False, s.pt(3, 7))
    dims.addTangentDistanceDimension(near, True, far, True, s.pt(3.5, 5))
    k.raise_region(design, sk)


def _diameter(design):
    sk = k.new_sketch(design, "Diameter")
    dims = sk.sketchDimensions
    axis = k.polyline(sk, (8, 4), (11, 4))[0]
    axis.isCenterLine = True
    side = k.polyline(sk, (8, 5), (11, 5))[0]
    sk.geometricConstraints.addParallel(axis, side)
    s.drive(dims.addLinearDiameterDimension(axis, side, s.pt(12, 4.5)), "across")
    dims.addDistanceDimension(side.startSketchPoint, side.endSketchPoint, Orientation.AlignedDimensionOrientation, s.pt(9, 6), False)


def build(design):
    for name, value in (("major", "16"), ("ring", "4"), ("gap", "15"), ("across", "20")):
        s.user_parameter(design, name, value)
    _points(design)
    _round(design)
    _tangent(design)
    _diameter(design)


def run(_context):
    print(r.run_fixture(NAME, build))
