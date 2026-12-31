"""What the rib and web fixtures share: sketches in world coordinates, and the call that adds a rib or a web.

Points are world points in cm, so a curve does not depend on how the sketch of its plane is turned."""
from typing import NamedTuple, Optional

import _support as s
from _support import adsk, pt

OPS = adsk.fusion.FeatureOperations
NEW, JOIN, CUT = OPS.NewBodyFeatureOperation, OPS.JoinFeatureOperation, OPS.CutFeatureOperation


class Spec(NamedTuple):
    """The options of one rib or web. Sizes are expressions. `extended` is for a web only and `pull` for a rib only."""

    thickness: str = "t"
    symmetric: bool = True
    flipped: bool = False
    depth: Optional[str] = None
    draft: Optional[str] = None
    from_top: bool = False
    pull: object = None
    fillet: Optional[str] = None
    extended: Optional[bool] = None


def plane_at(root, height):
    """The XY plane moved up by the expression `height`."""
    plane_input = root.constructionPlanes.createInput()
    plane_input.setByOffset(root.xYConstructionPlane, s.expr(height))
    return root.constructionPlanes.add(plane_input)


def lines(sketch, points):
    """Joined lines through the world points."""
    local = [sketch.modelToSketchSpace(pt(*p)) for p in points]
    found = [sketch.sketchCurves.sketchLines.addByTwoPoints(local[0], local[1])]
    for point in local[2:]:
        found.append(sketch.sketchCurves.sketchLines.addByTwoPoints(found[-1].endSketchPoint, point))
    return found


def arc(sketch, start, middle, end):
    local = [sketch.modelToSketchSpace(pt(*p)) for p in (start, middle, end)]
    return [sketch.sketchCurves.sketchArcs.addByThreePoints(*local)]


def add(features, curves, body, spec):
    """Adds a rib or a web, by the collection `features`."""
    inp = features.createInput(curves, s.expr(spec.thickness), body)
    inp.isSymmetric = spec.symmetric
    inp.isFlipped = spec.flipped
    if spec.depth:
        inp.setDistanceExtent(s.expr(spec.depth))
    if spec.draft:
        inp.draftAngle = s.expr(spec.draft)
        if spec.pull:
            inp.draftPullDirection = spec.pull
        inp.isThicknessFromTop = spec.from_top
    if spec.fillet:
        inp.filletRadius = s.expr(spec.fillet)
    if spec.extended is not None:
        inp.isExtended = spec.extended
    return features.add(inp)
