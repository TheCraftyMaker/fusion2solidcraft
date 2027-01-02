"""Shared helpers of the sketch fixtures. Each fixture has a few named sketches, and an extrude of a region proves its shape."""
import _support as s
from _support import adsk

NEW_BODY = adsk.fusion.FeatureOperations.NewBodyFeatureOperation


def new_sketch(design, name, plane=None):
    root = design.rootComponent
    sk = root.sketches.add(plane or root.xYConstructionPlane)
    sk.name = name
    return sk


def raise_region(design, sketch, index=0, height="2 mm"):
    """Extrudes one region of the sketch into a new body."""
    return s.extrude(design.rootComponent, sketch.profiles.item(index), NEW_BODY, "one", height)


def polyline(sketch, *coords, closed=False):
    """Lines through the points, joined at shared sketch points."""
    lines = sketch.sketchCurves.sketchLines
    drawn = [lines.addByTwoPoints(s.pt(*coords[0]), s.pt(*coords[1]))]
    for c in coords[2:]:
        drawn.append(lines.addByTwoPoints(drawn[-1].endSketchPoint, s.pt(*c)))
    if closed:
        drawn.append(lines.addByTwoPoints(drawn[-1].endSketchPoint, drawn[0].startSketchPoint))
    return drawn
