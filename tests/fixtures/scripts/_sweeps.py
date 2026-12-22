"""Helpers of the sweep fixtures. A sweep starts on the YZ plane at x = 0 and runs along +X. Each one has its own band
along Y, so that the bodies do not touch."""
import math
from typing import NamedTuple, Optional

import _support as s
from _support import adsk, pt

NEW = adsk.fusion.FeatureOperations.NewBodyFeatureOperation


class Spec(NamedTuple):
    """How one sweep is made. Angles are expressions, `distance` is the fraction of the path, `scaling` is a member name
    of SweepProfileScalingOptions."""

    operation: object = NEW
    parallel: bool = False
    twist: Optional[str] = None
    taper: Optional[str] = None
    distance: Optional[float] = None
    rail: object = None
    scaling: Optional[str] = None
    surface_guide: object = None
    solid: bool = True
    bodies: Optional[list] = None


def sweep(root, profile, path, spec=Spec()):
    features = root.features.sweepFeatures
    inp = features.createInput(profile, path, spec.operation)
    if spec.parallel:
        inp.orientation = adsk.fusion.SweepOrientationTypes.ParallelOrientationType
    if spec.twist:
        inp.twistAngle = s.expr(spec.twist)
    if spec.taper:
        inp.taperAngle = s.expr(spec.taper)
    if spec.distance is not None:
        inp.distanceOne = adsk.core.ValueInput.createByReal(spec.distance)
    if spec.rail:
        inp.guideRail = spec.rail
    if spec.scaling:
        inp.profileScaling = getattr(adsk.fusion.SweepProfileScalingOptions, spec.scaling)
    if spec.surface_guide:
        inp.guideSurfaces = [spec.surface_guide]
    if not spec.solid:
        inp.isSolid = False
    if spec.bodies:
        inp.participantBodies = spec.bodies
    return features.add(inp)


def on_yz(root, y, z=0.0):
    """A sketch on the YZ plane and the sketch point of the world point (0, y, z)."""
    sk = root.sketches.add(root.yZConstructionPlane)
    return sk, sk.modelToSketchSpace(pt(0, y, z))


def circle_profile(root, y, radius=0.4, diameter=None):
    """A circle about (0, y, 0). `diameter` is an expression that a dimension of the circle follows."""
    sk, centre = on_yz(root, y)
    circle = sk.sketchCurves.sketchCircles.addByCenterRadius(centre, radius)
    if diameter:
        at = adsk.core.Point3D.create(centre.x + 2 * radius, centre.y + 2 * radius, 0)
        s.drive(sk.sketchDimensions.addDiameterDimension(circle, at), diameter)
    return sk.profiles.item(0)


def square_profile(root, y, half=0.4, shift=0.0):
    """A square of side 2 * half about (0, y + shift, 0)."""
    sk, centre = on_yz(root, y + shift)
    corner = sk.modelToSketchSpace(pt(0, y + shift + half, half))
    sk.sketchCurves.sketchLines.addCenterPointRectangle(centre, corner)
    return sk.profiles.item(0)


def line_sketch(root, start, end):
    sk = root.sketches.add(root.xYConstructionPlane)
    return sk.sketchCurves.sketchLines.addByTwoPoints(pt(*start), pt(*end))


def line_path(root, start, end):
    return root.features.createPath(line_sketch(root, start, end), False)


def curves_path(curves):
    return adsk.fusion.Path.create(s.collection(curves), adsk.fusion.ChainedCurveOptions.noChainedCurves)


def bend(root, y, turn=90.0, radius=1.5):
    """A line of 3 cm along +X and an arc of `turn` degrees tangent to it, in one sketch."""
    sk = root.sketches.add(root.xYConstructionPlane)
    line = sk.sketchCurves.sketchLines.addByTwoPoints(pt(0, y), pt(3, y))

    def on_arc(degrees):
        a = math.radians(degrees)
        return pt(3 + radius * math.sin(a), y + radius * (1 - math.cos(a)))

    arc = sk.sketchCurves.sketchArcs.addByThreePoints(line.endSketchPoint, on_arc(turn / 2), on_arc(turn))
    return line, arc
