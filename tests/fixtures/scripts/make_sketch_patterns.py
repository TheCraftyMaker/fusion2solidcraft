"""Sketch patterns: rectangular along a line and by default directions, circular over a full turn and over a part, and a polygon
constraint. The dimensions of the patterns follow user parameters."""
import _runner as r
import _sketch as k
import _support as s
from _support import adsk

NAME = "sketch_patterns"
Distance = adsk.fusion.PatternDistanceType


def _circle(sk, x, y, radius=0.2):
    return sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(x, y), radius)


def _rectangular(design):
    sk = k.new_sketch(design, "Grid")
    gc = sk.geometricConstraints
    along = k.polyline(sk, (0, -1), (2, -0.5))[0]
    along.isConstruction = True
    spaced = gc.createRectangularPatternInput([_circle(sk, 0, 0)], Distance.SpacingPatternDistanceType)
    spaced.setDirectionOne(along, s.expr("count"), s.expr("pitch"))
    gc.addRectangularPattern(spaced)
    extent = gc.createRectangularPatternInput([_circle(sk, 0, 3)], Distance.ExtentPatternDistanceType)
    extent.quantityOne, extent.distanceOne = s.expr("3"), s.expr("20 mm")
    extent.quantityTwo, extent.distanceTwo = s.expr("2"), s.expr("8 mm")
    gc.addRectangularPattern(extent)
    k.raise_region(design, sk)


def _circular(design):
    sk = k.new_sketch(design, "Ring")
    gc = sk.geometricConstraints
    full = gc.createCircularPatternInput([_circle(sk, 1.5, 0)], sk.originPoint)
    full.quantity = s.expr("count")
    full.totalAngle = s.expr("360 deg")
    gc.addCircularPattern(full)
    part = gc.createCircularPatternInput([_circle(sk, 3, 0)], sk.originPoint)
    part.quantity = s.expr("3")
    part.totalAngle = s.expr("90 deg")
    gc.addCircularPattern(part)
    k.raise_region(design, sk)


def _polygon(design):
    sk = k.new_sketch(design, "Hexagon")
    sides = sk.sketchCurves.sketchLines.addScribedPolygon(s.pt(8, 0), 6, 0.0, 1.0, True)
    lines = [sides.item(n) for n in range(sides.count)]
    if not any(c.objectType.endswith("PolygonConstraint") for c in sk.geometricConstraints):
        sk.geometricConstraints.addPolygon(lines)
    k.raise_region(design, sk)


def build(design):
    s.user_parameter(design, "count", "4", "")
    s.user_parameter(design, "pitch", "7")
    _rectangular(design)
    _circular(design)
    _polygon(design)


def run(_context):
    print(r.run_fixture(NAME, build))
