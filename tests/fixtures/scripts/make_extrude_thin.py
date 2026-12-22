"""Thin extrudes of closed profiles and open curves with each wall location, also on two sides, symmetric, as a join and as
a cut. The two-sided extrude with two thicknesses has no SolidCraft match."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "extrude_thin"


def rectangle(root, x, y, w=2.0, h=1.0):
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(x, y), pt(x + w, y + h))
    return sk.profiles.item(0)


def line(root, x, y, *more):
    """An open profile of a line from (x, y) to (x + 2, y), followed by lines to the points of `more`."""
    sk = root.sketches.add(root.xYConstructionPlane)
    lines = sk.sketchCurves.sketchLines
    first = lines.addByTwoPoints(pt(x, y), pt(x + 2, y))
    end = first.endSketchPoint
    for point in more:
        end = lines.addByTwoPoints(end, pt(*point)).endSketchPoint
    return root.createOpenProfile(first, bool(more))


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "wall", "1")
    feats = root.features.extrudeFeatures
    ops = adsk.fusion.FeatureOperations
    new = ops.NewBodyFeatureOperation
    where = adsk.fusion.ThinExtrudeWallLocation
    side1, center, side2 = where.Side1, where.Center, where.Side2

    def distance(text):
        return lambda inp: inp.setDistanceExtent(False, s.expr(text))

    def thin(profile, location, setup=distance("5 mm"), operation=new, second=()):
        inp = feats.createInput(profile, operation)
        setup(inp)
        inp.setThinExtrude(location, s.expr("wall"), *second)
        return feats.add(inp)

    for n, location in enumerate((side1, side2, center)):
        thin(rectangle(root, 4 * n, 0), location)
    holed = root.sketches.add(root.xYConstructionPlane)
    holed.sketchCurves.sketchLines.addTwoPointRectangle(pt(12, 0), pt(15, 3))
    holed.sketchCurves.sketchCircles.addByCenterRadius(pt(13.5, 1.5), 0.7)
    ring = max((holed.profiles.item(i) for i in range(holed.profiles.count)), key=lambda p: p.profileLoops.count)
    thin(ring, side1)

    for n, location in enumerate((side1, side2, center)):
        thin(line(root, 4 * n, 6), location)
    thin(line(root, 12, 6, (14, 8)), side1)
    thin(line(root, 16, 6, (18, 8)), side2)
    arc_sketch = root.sketches.add(root.xYConstructionPlane)
    arc = arc_sketch.sketchCurves.sketchArcs.addByThreePoints(pt(20, 6), pt(21, 7), pt(22, 6))
    thin(root.createOpenProfile(arc, False), side1)

    thin(rectangle(root, 0, 10), side2, setup=lambda i: i.setTwoSidesDistanceExtent(s.expr("5 mm"), s.expr("3 mm")),
         second=(side2, s.expr("wall")))
    thin(rectangle(root, 4, 10), center, setup=lambda i: i.setSymmetricExtent(s.expr("8 mm"), True))
    thin(rectangle(root, 8, 10), side1, distance("-5 mm"))

    s.extrude(root, rectangle(root, 0, 14, 4, 4), new, "one", "4 mm")
    thin(rectangle(root, 1, 15, 2, 2), side2, operation=ops.JoinFeatureOperation, setup=distance("8 mm"))
    s.extrude(root, rectangle(root, 6, 14, 4, 4), new, "one", "4 mm")
    thin(rectangle(root, 7, 15, 2, 2), side1, operation=ops.CutFeatureOperation, setup=distance("2 mm"))

    two = feats.createInput(rectangle(root, 12, 10), new)
    two.setTwoSidesDistanceExtent(s.expr("5 mm"), s.expr("3 mm"))
    two.setThinExtrude(side1, s.expr("1 mm"), side1, s.expr("2 mm"))
    feats.add(two)


def run(_context):
    print(r.run_fixture(NAME, build))
