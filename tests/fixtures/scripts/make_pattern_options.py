"""The pattern options that make_pattern does not use. Each seed is an L-shaped body, so a copy with the wrong direction or
the wrong turn shows.

Rectangular with a negative distance, and symmetric with an odd and an even quantity. Circular over 270 degrees, symmetric
over 90 degrees with an odd and an even quantity, and with a negative angle. Holes over a part of a turn, about a cylinder
face and about the bottom edge of a disc. On a path: turned along an arc over an extent, with the
corner and then the centre of the body on the start of the arc; flipped from its end, with a start point, flipped from a
start point, and along an edge."""
from typing import NamedTuple, Optional

import _runner as r
import _support as s
from _support import adsk

NAME = "pattern_options"
OPS = adsk.fusion.FeatureOperations
DISTANCE = adsk.fusion.PatternDistanceType


def _seed(root, x0, y0):
    """An L-shaped body with its corner at x0, y0: 6 by 4 mm, 3 mm high."""
    sk = root.sketches.add(root.xYConstructionPlane)
    corners = [(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.4), (0, 0.4)]
    points = [s.pt(x0 + x, y0 + y) for x, y in corners]
    lines = sk.sketchCurves.sketchLines
    first = last = lines.addByTwoPoints(points[0], points[1])
    for point in points[2:]:
        last = lines.addByTwoPoints(last.endSketchPoint, point)
    lines.addByTwoPoints(last.endSketchPoint, first.startSketchPoint)
    return s.extrude(root, sk.profiles.item(0), OPS.NewBodyFeatureOperation, "one", "3 mm").bodies.item(0)


def _rectangular(root, body, quantity, distance, symmetric=False):
    feats = root.features.rectangularPatternFeatures
    inp = feats.createInput(s.collection([body]), root.xConstructionAxis, s.expr(quantity), s.expr(distance),
                            DISTANCE.SpacingPatternDistanceType)
    inp.setDirectionTwo(root.yConstructionAxis, s.expr("1"), s.expr("0 mm"))
    inp.isSymmetricInDirectionOne = symmetric
    return feats.add(inp)


class Turn(NamedTuple):
    """The instances about an axis, which is the Z axis when not given."""

    quantity: str
    angle: str
    symmetric: bool = False
    axis: Optional[object] = None


def _circular(root, entity, turn):
    feats = root.features.circularPatternFeatures
    inp = feats.createInput(s.collection([entity]), turn.axis or root.zConstructionAxis)
    inp.quantity = s.expr(turn.quantity)
    inp.totalAngle = s.expr(turn.angle)
    inp.isSymmetric = turn.symmetric
    return feats.add(inp)


def _disc_with_hole(root, x0):
    """A disc of radius 20 mm at x0 with one hole. Returns the body and the hole feature."""
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(x0, 20.0), 2.0)
    disc = s.extrude(root, sk.profiles.item(0), OPS.NewBodyFeatureOperation, "one", "5 mm").bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(x0 + 1.3, 20.0), 0.2)
    return disc, s.extrude(root, sk.profiles.item(0), OPS.CutFeatureOperation, "one", "5 mm")


def _on_path(root, body, curve, distance, options):
    """Three copies on the path. `options` holds properties of the pattern input."""
    feats = root.features.pathPatternFeatures
    kind = options.pop("distance_type", DISTANCE.SpacingPatternDistanceType)
    inp = feats.createInput(s.collection([body]), root.features.createPath(curve, False), s.expr("3"), s.expr(distance), kind)
    for name, value in options.items():
        setattr(inp, name, value)
    return feats.add(inp)


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "sp", "12")
    s.user_parameter(design, "turn", "270", "deg")

    _rectangular(root, _seed(root, 0.0, 0.0), "3", "-sp")
    _rectangular(root, _seed(root, 20.0, 0.0), "3", "sp", symmetric=True)
    _rectangular(root, _seed(root, 20.0, 3.0), "4", "sp", symmetric=True)

    _circular(root, _seed(root, 5.0, 0.0), Turn("4", "turn"))
    _circular(root, _seed(root, 8.0, 0.0), Turn("3", "90 deg", symmetric=True))
    _circular(root, _seed(root, 11.0, 0.0), Turn("3", "-60 deg"))
    _circular(root, _seed(root, 14.0, 0.0), Turn("4", "90 deg", symmetric=True))

    disc, hole = _disc_with_hole(root, 0.0)
    side = max((f for f in disc.faces if f.geometry.objectType == "adsk::core::Cylinder"), key=lambda f: f.area)
    _circular(root, hole, Turn("3", "100 deg", axis=side))
    disc, hole = _disc_with_hole(root, 6.0)
    rim = max((e for e in disc.edges if e.pointOnEdge.z < 0.01), key=lambda e: e.length)
    _circular(root, hole, Turn("3", "100 deg", axis=rim))

    sk = root.sketches.add(root.xYConstructionPlane)
    arc = sk.sketchCurves.sketchArcs.addByCenterStartSweep(s.pt(30.0, 0.0), s.pt(34.0, 0.0), 1.5)
    centred = sk.sketchCurves.sketchArcs.addByCenterStartSweep(s.pt(30.0, 10.0), s.pt(34.0, 10.0), 1.5)
    line = sk.sketchCurves.sketchLines.addByTwoPoints(s.pt(30.0, -6.0), s.pt(38.0, -6.0))
    turned = {"isOrientationAlongPath": True, "distance_type": DISTANCE.ExtentPatternDistanceType}
    _on_path(root, _seed(root, 34.0, 0.0), arc, "40 mm", dict(turned))
    _on_path(root, _seed(root, 33.7, 9.8), centred, "40 mm", dict(turned))
    _on_path(root, _seed(root, 38.0, -6.0), line, "sp", {"isFlipDirection": True, "startPoint": 1.0})
    _on_path(root, _seed(root, 32.0, -7.0), line, "sp", {"startPoint": 0.25})
    _on_path(root, _seed(root, 36.0, -8.0), line, "sp", {"isFlipDirection": True, "startPoint": 0.75})

    rail = _seed(root, 30.0, -12.0)
    edge = max((e for e in rail.edges if e.geometry.objectType == "adsk::core::Line3D"), key=lambda e: e.length)
    _on_path(root, _seed(root, 30.0, -14.0), edge, "2 mm", {})


def run(_context):
    print(r.run_fixture(NAME, build))
