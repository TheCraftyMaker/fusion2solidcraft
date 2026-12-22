"""Surface extrudes, profiles of two sketches, a sketch text with a profile, and the New Component operation."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "extrude_other"


def sketch(root):
    return root.sketches.add(root.xYConstructionPlane)


def rectangle(root, x, y, w=1.0, h=1.0):
    sk = sketch(root)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(x, y), pt(x + w, y + h))
    return sk.profiles.item(0)


def text_and_circle(root, x, y):
    """A sketch with a circle and a text beside it. Returns both as the profiles of one extrude."""
    sk = sketch(root)
    sk.sketchCurves.sketchCircles.addByCenterRadius(pt(x + 0.6, y + 0.6), 0.4)
    inp = sk.sketchTexts.createInput2("AB", 0.6)
    inp.setAsMultiLine(pt(x + 1.3, y + 0.2), pt(x + 3.0, y + 1.0), adsk.core.HorizontalAlignments.LeftHorizontalAlignment,
                       adsk.core.VerticalAlignments.BottomVerticalAlignment, 0)
    text = sk.sketchTexts.add(inp)
    return s.collection([sk.profiles.item(0), text])


def build(design):
    root = design.rootComponent
    feats = root.features.extrudeFeatures
    ops = adsk.fusion.FeatureOperations
    new, join, cut = ops.NewBodyFeatureOperation, ops.JoinFeatureOperation, ops.CutFeatureOperation
    s.user_parameter(design, "height", "5")

    def extrude(profile, operation=new, depth="height", solid=True, setup=None):
        inp = feats.createInput(profile, operation)
        if setup:
            setup(inp)
        else:
            inp.setDistanceExtent(False, s.expr(depth))
        if not solid:
            inp.isSolid = False
        return feats.add(inp)

    extrude(rectangle(root, 0, 0), solid=False)
    line = sketch(root).sketchCurves.sketchLines.addByTwoPoints(pt(3, 0), pt(4, 1))
    extrude(root.createOpenProfile(line, False), solid=False)
    extrude(rectangle(root, 6, 0), solid=False,
            setup=lambda i: i.setTwoSidesDistanceExtent(s.expr("5 mm"), s.expr("3 mm")))
    extrude(rectangle(root, 9, 0), solid=False, setup=lambda i: i.setSymmetricExtent(s.expr("8 mm"), True))

    pair = [rectangle(root, 0, 4), rectangle(root, 3, 4)]
    extrude(s.collection(pair))
    extrude(rectangle(root, 6, 4, 6, 2), depth="4 mm")
    extrude(s.collection([rectangle(root, 6.5, 4.5), rectangle(root, 10, 4.5)]), join, "8 mm")
    extrude(s.collection([rectangle(root, 8, 4.5, 0.5, 0.5), rectangle(root, 9, 4.5, 0.5, 0.5)]), cut, "2 mm")

    extrude(rectangle(root, 0, 8, 4, 2), depth="4 mm")
    extrude(text_and_circle(root, 0.2, 8.4), cut, "1 mm")
    extrude(rectangle(root, 5, 8, 4, 2), depth="4 mm")
    extrude(text_and_circle(root, 5.2, 8.4), join, "6 mm")
    extrude(text_and_circle(root, 10, 8.4))

    extrude(rectangle(root, 0, 12, 2, 2), ops.NewComponentFeatureOperation)


def run(_context):
    print(r.run_fixture(NAME, build))
