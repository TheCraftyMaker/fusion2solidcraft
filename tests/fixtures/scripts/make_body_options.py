"""Split Body with tools that are not extended or are joined curves, and Combine into a new component.

Each case stands on its own part of the X axis, so one case does not change another."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "body_options"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    _split_by_line(root, 0.0)
    _split_by_spline(root, 5.0)
    _split_by_sheet(root, 10.0)
    _split_by_solid(design, 15.0)
    _combine_into_component(design, 20.0)
    _split_by_chain(design, 30.0, False, 0)
    _split_by_chain(design, 36.0, True, 1)


def _u_body(root, x):
    """A U seen from above: two arms 1 cm wide with a 1 cm gap, 1 cm high."""
    sk = root.sketches.add(root.xYConstructionPlane)
    corners = [(0, 0), (3, 0), (3, 2), (2, 2), (2, 0.5), (1, 0.5), (1, 2), (0, 2)]
    lines = sk.sketchCurves.sketchLines
    first = lines.addByTwoPoints(pt(x + corners[0][0], corners[0][1]), pt(x + corners[1][0], corners[1][1]))
    last = first
    for cx, cy in corners[2:]:
        last = lines.addByTwoPoints(last.endSketchPoint, pt(x + cx, cy))
    lines.addByTwoPoints(last.endSketchPoint, first.startSketchPoint)
    new = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    return s.extrude(root, sk.profiles.item(0), new, "one", "d").bodies.item(0)


def _split(root, body, tool):
    splits = root.features.splitBodyFeatures
    splits.add(splits.createInput(body, tool, False))


def _split_by_line(root, x):
    body = _u_body(root, x)
    sk = root.sketches.add(root.xYConstructionPlane)
    _split(root, body, sk.sketchCurves.sketchLines.addByTwoPoints(pt(x - 0.2, 1.2), pt(x + 1.2, 1.2)))


def _split_by_spline(root, x):
    body = _u_body(root, x)
    sk = root.sketches.add(root.xYConstructionPlane)
    points = s.collection([pt(x - 0.2, 1.2), pt(x + 0.5, 1.4), pt(x + 1.2, 1.2)])
    _split(root, body, sk.sketchCurves.sketchFittedSplines.add(points))


def _split_by_sheet(root, x):
    """A surface body through one arm only."""
    body = _u_body(root, x)
    sk = root.sketches.add(root.xYConstructionPlane)
    line = sk.sketchCurves.sketchLines.addByTwoPoints(pt(x - 0.2, 1.2), pt(x + 1.2, 1.2))
    extrudes = root.features.extrudeFeatures
    inp = extrudes.createInput(root.createOpenProfile(line, False), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    inp.setSymmetricExtent(s.expr("30 mm"), True)
    inp.isSolid = False
    _split(root, body, extrudes.add(inp).bodies.item(0))


def _split_by_solid(design, x):
    """A box that passes through one arm only."""
    root = design.rootComponent
    body = _u_body(root, x)
    tool = s.block(design, s.Rect(x - 0.2, 1.0, s.Size(1.4, "14 mm"), s.Size(0.4, "4 mm")), "30 mm").bodies.item(0)
    _split(root, body, tool)


def _split_by_chain(design, x, extended, picked):
    """A block and three joined lines that make a U. Fusion cuts along all three, whichever one is picked."""
    root = design.rootComponent
    body = s.block(design, s.Rect(x, 0, s.Size(4.0, "40 mm"), s.Size(2.0, "20 mm")), "10 mm").bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    lines = sk.sketchCurves.sketchLines
    first = lines.addByTwoPoints(pt(x + 1, 2.5), pt(x + 1, 1))
    middle = lines.addByTwoPoints(first.endSketchPoint, pt(x + 3, 1))
    last = lines.addByTwoPoints(middle.endSketchPoint, pt(x + 3, 2.5))
    splits = root.features.splitBodyFeatures
    splits.add(splits.createInput(body, (first, middle, last)[picked], extended))


def _combine_into_component(design, x):
    """A join and a cut that each put their result into a new component. The cut keeps its tool."""
    root = design.rootComponent
    combines = root.features.combineFeatures
    ops = adsk.fusion.FeatureOperations
    for offset, operation, keep in ((0.0, ops.JoinFeatureOperation, False), (4.0, ops.CutFeatureOperation, True)):
        left = x + offset
        target = s.block(design, s.Rect(left, 0)).bodies.item(0)
        tool = s.block(design, s.Rect(left + 1.5, 0.2, s.Size(1.0, "10 mm"), s.Size(0.6, "6 mm")), "5 mm").bodies.item(0)
        inp = combines.createInput(target, s.collection([tool]))
        inp.operation = operation
        inp.isKeepToolBodies = keep
        inp.isNewComponent = True
        combines.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
