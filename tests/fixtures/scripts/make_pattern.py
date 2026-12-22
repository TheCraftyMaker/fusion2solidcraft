"""Rectangular, circular and path patterns of features and of bodies.

The design has a two-direction pattern of a hole, a symmetric extent pattern of a body, a circular pattern of a hole about
a cylinder face with the adjust compute option, a partial circular pattern of a body with one suppressed instance, and a
pattern of a body on a sketch line. Each pattern works on its own seed, so the patterns do not touch each other."""
from typing import NamedTuple, Optional, Tuple

import _runner as r
import _support as s
from _support import adsk

NAME = "pattern"
OPS = adsk.fusion.FeatureOperations
DISTANCE = adsk.fusion.PatternDistanceType


class Box(NamedTuple):
    """An axis-aligned box on the XY plane: the lower left corner and the sizes in cm, the depth as an expression."""

    x0: float
    y0: float
    width: float
    height: float
    depth: str


class Rows(NamedTuple):
    """The rows of a rectangular pattern along X, and along Y when `two` gives its quantity and distance."""

    quantity: str
    distance: str
    distance_type: int
    two: Optional[Tuple[str, str]] = None
    symmetric: bool = False


class Turn(NamedTuple):
    """A circular pattern about `axis`. A full turn when `angle` is None."""

    axis: object
    quantity: str
    angle: Optional[str] = None
    compute: Optional[int] = None


def _sketch(root):
    return root.sketches.add(root.xYConstructionPlane)


def _box(root, box):
    sk = _sketch(root)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(s.pt(box.x0, box.y0), s.pt(box.x0 + box.width, box.y0 + box.height))
    return s.extrude(root, sk.profiles.item(0), OPS.NewBodyFeatureOperation, "one", box.depth)


def _disc(root, cx, cy, radius, depth):
    sk = _sketch(root)
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(cx, cy), radius)
    return s.extrude(root, sk.profiles.item(0), OPS.NewBodyFeatureOperation, "one", depth)


def _hole(root, cx, cy, radius, depth):
    sk = _sketch(root)
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(cx, cy), radius)
    return s.extrude(root, sk.profiles.item(0), OPS.CutFeatureOperation, "one", depth)


def _rectangular(root, entities, rows):
    feats = root.features.rectangularPatternFeatures
    inp = feats.createInput(s.collection(entities), root.xConstructionAxis, s.expr(rows.quantity), s.expr(rows.distance),
                            rows.distance_type)
    if rows.two:
        inp.setDirectionTwo(root.yConstructionAxis, s.expr(rows.two[0]), s.expr(rows.two[1]))
    inp.isSymmetricInDirectionOne = rows.symmetric
    return feats.add(inp)


def _circular(root, entities, turn):
    feats = root.features.circularPatternFeatures
    inp = feats.createInput(s.collection(entities), turn.axis)
    inp.quantity = s.expr(turn.quantity)
    if turn.angle:
        inp.totalAngle = s.expr(turn.angle)
    if turn.compute is not None:
        inp.patternComputeOption = turn.compute
    return feats.add(inp)


def _on_path(root, entities, curve, quantity, distance):
    feats = root.features.pathPatternFeatures
    path = root.features.createPath(curve, False)
    inp = feats.createInput(s.collection(entities), path, s.expr(quantity), s.expr(distance), DISTANCE.SpacingPatternDistanceType)
    return feats.add(inp)


def _suppress(design, pattern, position):
    """Suppresses one element. Fusion takes the change only with the marker just before the pattern."""
    ident = pattern.patternElements.item(position).id
    pattern.timelineObject.rollTo(True)
    pattern.suppressedElementsIds = [ident]
    design.timeline.moveToEnd()


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "n", "3", "")
    s.user_parameter(design, "sp", "15")
    s.user_parameter(design, "plate_t", "5")

    _box(root, Box(0.0, 0.0, 8.0, 6.0, "plate_t"))
    hole = _hole(root, 0.5, 0.5, 0.2, "plate_t")
    _rectangular(root, [hole], Rows("n", "sp", DISTANCE.SpacingPatternDistanceType, two=("2", "20 mm")))

    cube = _box(root, Box(12.0, 0.0, 0.5, 0.5, "5 mm")).bodies.item(0)
    _rectangular(root, [cube], Rows("3", "20 mm", DISTANCE.ExtentPatternDistanceType, symmetric=True))

    disc = _disc(root, 0.0, -20.0, 2.0, "plate_t").bodies.item(0)
    ring_hole = _hole(root, 1.2, -20.0, 0.2, "plate_t")
    side = max((f for f in disc.faces if f.geometry.objectType == "adsk::core::Cylinder"), key=lambda f: f.area)
    _circular(root, [ring_hole], Turn(side, "6", compute=adsk.fusion.PatternComputeOptions.AdjustPatternCompute))

    block = _box(root, Box(-6.0, 0.0, 0.8, 0.3, "5 mm")).bodies.item(0)
    partial = _circular(root, [block], Turn(root.zConstructionAxis, "4", angle="90 deg"))
    _suppress(design, partial, 2)

    sk = _sketch(root)
    line = sk.sketchCurves.sketchLines.addByTwoPoints(s.pt(0.0, -12.0), s.pt(6.0, -12.0))
    seed = _box(root, Box(-0.25, -12.25, 0.7, 0.4, "5 mm")).bodies.item(0)
    _on_path(root, [seed], line, "4", "15 mm")


def run(_context):
    print(r.run_fixture(NAME, build))
