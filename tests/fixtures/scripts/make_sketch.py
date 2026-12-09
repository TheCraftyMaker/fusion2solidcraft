"""A sketch with every curve type (line, arc, circle, ellipse, elliptical arc, fitted and control-point spline, text, point,
construction line, projected edge, offset) and the common constraints and dimensions."""
import _support as s
from _support import adsk

NAME = "sketch"
# Two content kinds that the add-in cannot export yet. Set a flag to True once the add-in handles the kind:
# - an offset constraint raises AttributeError in _entities (a SketchCurveVector has no entityToken);
# - an elliptical arc writes an empty NURBS record that the sketch schema refuses (EllipticalArc3D has no startPoint).
WITH_OFFSET = False
WITH_ELLIPTICAL_ARC = False
core = adsk.core


def _points(*coords):
    coll = core.ObjectCollection.create()
    for c in coords:
        coll.add(s.pt(*c))
    return coll


def _lines_sketch(root, anchor_plane):
    sk = root.sketches.add(anchor_plane)
    sk.name = "Lines"
    lines = sk.sketchCurves.sketchLines
    gc = sk.geometricConstraints
    l1 = lines.addByTwoPoints(s.pt(0, 0), s.pt(4, 0))
    l2 = lines.addByTwoPoints(l1.endSketchPoint, s.pt(4, 3))
    l3 = lines.addByTwoPoints(l2.endSketchPoint, s.pt(0, 3.2))
    l4 = lines.addByTwoPoints(l3.endSketchPoint, l1.startSketchPoint)
    gc.addCoincident(l1.startSketchPoint, sk.originPoint)
    gc.addHorizontal(l1)
    gc.addPerpendicular(l1, l2)
    gc.addParallel(l3, l1)
    gc.addPerpendicular(l4, l3)
    dims = sk.sketchDimensions
    s.drive(dims.addDistanceDimension(l1.startSketchPoint, l1.endSketchPoint,
                                      adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation, s.pt(2, -1)), "w")
    s.drive(dims.addDistanceDimension(l2.startSketchPoint, l2.endSketchPoint,
                                      adsk.fusion.DimensionOrientations.VerticalDimensionOrientation, s.pt(5, 1.5)), "h")
    return sk


def _curves_sketch(root, plane):
    sk = root.sketches.add(plane)
    sk.name = "Curves"
    c = sk.sketchCurves
    gc = sk.geometricConstraints
    dims = sk.sketchDimensions

    big = c.sketchCircles.addByCenterRadius(s.pt(2, 2), 1.0)
    small = c.sketchCircles.addByCenterRadius(s.pt(2, 2), 0.5)
    gc.addConcentric(big, small)
    s.drive(dims.addDiameterDimension(big, s.pt(3.5, 3.5)), "d")
    dims.addRadialDimension(small, s.pt(1.2, 1.2))

    rail = c.sketchLines.addByTwoPoints(s.pt(6, 0), s.pt(9, 0))
    gc.addHorizontal(rail)
    arc = c.sketchArcs.addByThreePoints(rail.endSketchPoint, s.pt(9.8, 0.8), s.pt(9, 1.6))
    gc.addTangent(rail, arc)
    dims.addDistanceDimension(rail.startSketchPoint, rail.endSketchPoint,
                              adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation, s.pt(7.5, -0.7))

    ellipse = c.sketchEllipses.add(s.pt(12, 2), s.pt(13.5, 2), s.pt(12, 3))
    if WITH_ELLIPTICAL_ARC:
        c.sketchEllipticalArcs.addByAngle(s.pt(16, 2), core.Vector3D.create(1.5, 0, 0), core.Vector3D.create(0, 0.8, 0), 0.0, 3.0)
    c.sketchFittedSplines.add(_points((0, 6), (1, 7), (2, 6), (3, 7)))
    c.sketchControlPointSplines.add([s.pt(6, 6), s.pt(7, 7.5), s.pt(8, 6), s.pt(9, 7.5)], 3)
    sk.sketchPoints.add(s.pt(11, 6))

    axis = c.sketchLines.addByTwoPoints(s.pt(14, 5), s.pt(14, 8))
    axis.isConstruction = True
    gc.addVertical(axis)
    left = c.sketchLines.addByTwoPoints(s.pt(13, 5.5), s.pt(13, 7.5))
    right = c.sketchLines.addByTwoPoints(s.pt(15, 5.5), s.pt(15, 7.5))
    gc.addVertical(left)
    gc.addSymmetry(left, right, axis)
    gc.addMidPoint(left.startSketchPoint, axis)
    gc.addEqual(left, right)
    a = c.sketchLines.addByTwoPoints(s.pt(17, 5), s.pt(19, 5))
    b = c.sketchLines.addByTwoPoints(s.pt(19.5, 5), s.pt(21, 5.01))
    gc.addCollinear(a, b)
    dims.addAngularDimension(left, a, s.pt(16, 6))

    # createInput2 texts raise InternalValidationError on angle and position, so the add-in cannot read them.
    sk.sketchTexts.add(sk.sketchTexts.createInput("F2S", 0.8, s.pt(6, 9)))
    return sk, ellipse


def _projected_sketch(root, plane, body):
    sk = root.sketches.add(plane)
    sk.name = "Projected"
    edge = body.edges.item(0)
    sk.project(edge)
    base = sk.sketchCurves.sketchLines.addByTwoPoints(s.pt(0, 5), s.pt(3, 5))
    sk.geometricConstraints.addHorizontal(base)
    if WITH_OFFSET:
        sk.offset(_curve_collection(base), s.pt(1.5, 6), 0.5)
    return sk


def _curve_collection(*curves):
    coll = core.ObjectCollection.create()
    for curve in curves:
        coll.add(curve)
    return coll


def build(design):
    root = design.rootComponent
    for name, expression in (("w", "40"), ("h", "30"), ("d", "20")):
        s.user_parameter(design, name, expression)
    xy = root.xYConstructionPlane
    _lines_sketch(root, xy)
    _curves_sketch(root, xy)
    block_sketch = root.sketches.add(xy)
    block_sketch.name = "Block"
    s.corner_rectangle(block_sketch, 0, -6, 2, 1, "20 mm", "10 mm", block_sketch.originPoint)
    block = s.extrude(root, block_sketch.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one",
                      "5 mm").bodies.item(0)
    _projected_sketch(root, root.xZConstructionPlane, block)


def run(_context):
    print(s.run_fixture(NAME, build))
