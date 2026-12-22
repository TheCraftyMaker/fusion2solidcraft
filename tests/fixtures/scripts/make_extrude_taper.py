"""Tapered extrudes: a positive and a negative angle, a negative distance, symmetric, both sides with their own angles
(one of them zero), a circle, a start offset and a cut."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "extrude_taper"


def rectangle(root, x, y, w=2.0, h=2.0):
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(x, y), pt(x + w, y + h))
    return sk.profiles.item(0)


def distance(text):
    return adsk.fusion.DistanceExtentDefinition.create(s.expr(text))


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "lean", "10", "deg")
    s.user_parameter(design, "depth", "10")
    feats = root.features.extrudeFeatures
    ops = adsk.fusion.FeatureOperations
    new = ops.NewBodyFeatureOperation
    positive = adsk.fusion.ExtentDirections.PositiveExtentDirection

    def one_side(profile, angle, depth="depth", operation=new):
        inp = feats.createInput(profile, operation)
        inp.setOneSideExtent(distance(depth), positive, s.expr(angle))
        return feats.add(inp)

    one_side(rectangle(root, 0, 0), "lean")
    one_side(rectangle(root, 4, 0), "-10 deg")

    back = feats.createInput(rectangle(root, 8, 0), new)
    back.setDistanceExtent(False, s.expr("-10 mm"))
    back.taperAngle = s.expr("10 deg")
    feats.add(back)

    sym = feats.createInput(rectangle(root, 12, 0), new)
    sym.setSymmetricExtent(s.expr("depth"), False, s.expr("10 deg"))
    feats.add(sym)

    for x, first, second in ((16, "10 deg", "-5 deg"), (20, "0 deg", "5 deg"), (24, "10 deg", "0 deg")):
        inp = feats.createInput(rectangle(root, x, 0), new)
        inp.setTwoSidesExtent(distance("10 mm"), distance("5 mm"), s.expr(first), s.expr(second))
        feats.add(inp)

    circle = root.sketches.add(root.xYConstructionPlane)
    circle.sketchCurves.sketchCircles.addByCenterRadius(pt(29, 1), 1)
    one_side(circle.profiles.item(0), "15 deg")

    offset = feats.createInput(rectangle(root, 32, 0), new)
    offset.startExtent = adsk.fusion.OffsetStartDefinition.create(s.expr("3 mm"))
    offset.setOneSideExtent(distance("10 mm"), positive, s.expr("10 deg"))
    feats.add(offset)

    one_side(rectangle(root, 36, 0, 3, 3), "0 deg", "10 mm")
    one_side(rectangle(root, 37, 1, 1, 1), "-10 deg", "5 mm", ops.CutFeatureOperation)


def run(_context):
    print(r.run_fixture(NAME, build))
