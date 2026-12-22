"""Shared helpers of the loft fixtures. The designs of a fixture stand apart along X.

Points are world points in cm, so a profile does not depend on how the sketch of its plane is turned."""
import math

import _support as s
from _support import adsk, pt

OPS = adsk.fusion.FeatureOperations
NEW, JOIN, CUT = OPS.NewBodyFeatureOperation, OPS.JoinFeatureOperation, OPS.CutFeatureOperation


def plane_at(root, height_mm):
    """The XY plane, or a construction plane at this height above it."""
    if not height_mm:
        return root.xYConstructionPlane
    plane_input = root.constructionPlanes.createInput()
    plane_input.setByOffset(root.xYConstructionPlane, s.mm(height_mm))
    return root.constructionPlanes.add(plane_input)


def in_sketch(sketch, x, y, z):
    return sketch.modelToSketchSpace(pt(x, y, z))


def circle(root, x, height_mm, radius, diameter=None):
    """The profile of a circle about (x, 0) on the plane at this height. diameter is the expression that its diameter
    dimension follows."""
    sk = root.sketches.add(plane_at(root, height_mm))
    center = in_sketch(sk, x, 0, height_mm / 10)
    curve = sk.sketchCurves.sketchCircles.addByCenterRadius(center, radius)
    if diameter:
        dimension = sk.sketchDimensions.addDiameterDimension(curve, pt(center.x + radius * 2, center.y + radius * 2))
        s.drive(dimension, diameter)
    return sk.profiles.item(0)


def polygon(root, height_mm, corners):
    """The profile of a closed polygon of (x, y) corners on the plane at this height."""
    sk = root.sketches.add(plane_at(root, height_mm))
    points = [in_sketch(sk, x, y, height_mm / 10) for x, y in corners]
    lines = sk.sketchCurves.sketchLines
    first = previous = lines.addByTwoPoints(points[0], points[1])
    for point in points[2:]:
        previous = lines.addByTwoPoints(previous.endSketchPoint, point)
    lines.addByTwoPoints(previous.endSketchPoint, first.startSketchPoint)
    return sk.profiles.item(0)


def square(x, half, turn_deg=0):
    """The corners of a square about (x, 0), turned by `turn_deg`."""
    radius = half * math.sqrt(2)
    angles = [math.radians(45 + 90 * n + turn_deg) for n in range(4)]
    return [(x + radius * math.cos(a), radius * math.sin(a)) for a in angles]


def sketch_point(root, x, height_mm):
    sk = root.sketches.add(plane_at(root, height_mm))
    return sk.sketchPoints.add(in_sketch(sk, x, 0, height_mm / 10))


def loft(root, sections, operation=NEW, prepare=None, bodies=None):
    """A loft through the sections. prepare(input, added sections) sets end conditions, rails or the closed flag."""
    loft_input = root.features.loftFeatures.createInput(operation)
    added = [loft_input.loftSections.add(section) for section in sections]
    if prepare:
        prepare(loft_input, added)
    if bodies:
        loft_input.participantBodies = bodies
    return root.features.loftFeatures.add(loft_input)


def cylinder(root, x, radius, height):
    """A new cylinder on the XY plane, as the body that a face section or a cut starts from. Returns the extrude."""
    return s.extrude(root, circle(root, x, 0, radius), NEW, "one", "%s cm" % height)
