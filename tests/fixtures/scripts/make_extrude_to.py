"""Extrude up to a face, a plane, a vertex and a body, and from a face or a plane, with offsets of both signs. A Fusion offset
goes along the normal of the target, so the targets face up and down. The extrude to a body has no SolidCraft match."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "extrude_to"


def rectangle(root, x, y, w=0.5, h=0.5):
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(x, y), pt(x + w, y + h))
    return sk.profiles.item(0)


def to(entity, offset="0 mm"):
    return adsk.fusion.ToEntityExtentDefinition.create(entity, False, s.expr(offset))


def one_side(root, profile, extent, operation=None, direction=None):
    feats = root.features.extrudeFeatures
    inp = feats.createInput(profile, operation or adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    inp.setOneSideExtent(extent, direction if direction is not None else adsk.fusion.ExtentDirections.PositiveExtentDirection)
    return feats.add(inp)


def start_from(root, profile, entity, offset, depth="3 mm"):
    feats = root.features.extrudeFeatures
    inp = feats.createInput(profile, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    inp.startExtent = adsk.fusion.FromEntityStartDefinition.create(entity, s.expr(offset))
    inp.setDistanceExtent(False, s.expr(depth))
    return feats.add(inp)


def plane_at(root, height):
    inp = root.constructionPlanes.createInput()
    inp.setByOffset(root.xYConstructionPlane, s.expr(height))
    return root.constructionPlanes.add(inp)


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "off", "2")
    feats = root.features.extrudeFeatures
    new = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    down = adsk.fusion.ExtentDirections.NegativeExtentDirection
    inp = feats.createInput(rectangle(root, 0, 0, 14, 3), new)
    inp.startExtent = adsk.fusion.OffsetStartDefinition.create(s.expr("10 mm"))
    inp.setDistanceExtent(False, s.expr("4 mm"))
    stop = feats.add(inp).bodies.item(0)
    top = max(stop.faces, key=lambda f: f.pointOnFace.z)
    bottom = min(stop.faces, key=lambda f: f.pointOnFace.z)
    high, low = plane_at(root, "20 mm"), plane_at(root, "-20 mm")
    middle = plane_at(root, "10 mm")

    for n, extent in enumerate((to(bottom), to(bottom, "off"), to(top, "2 mm"), to(top, "-2 mm"), to(high, "2 mm"))):
        one_side(root, rectangle(root, 0.2 + n, 0.2), extent)
    one_side(root, rectangle(root, 5.2, 0.2), to(low, "2 mm"), direction=down)
    corner = [v for v in stop.vertices if abs(v.geometry.z - 1.4) < 1e-6][0]
    one_side(root, rectangle(root, 6.2, 0.2), to(corner))

    two = feats.createInput(rectangle(root, 7.2, 0.2), new)
    two.setTwoSidesExtent(to(high), adsk.fusion.DistanceExtentDefinition.create(s.expr("3 mm")))
    feats.add(two)

    start_from(root, rectangle(root, 8.2, 0.2), bottom, "0 mm")
    start_from(root, rectangle(root, 9.2, 0.2), bottom, "1 mm")
    start_from(root, rectangle(root, 10.2, 0.2), middle, "off")
    start_from(root, rectangle(root, 11.2, 0.2), middle, "-2 mm")
    one_side(root, rectangle(root, 12.2, 0.2), to(stop))

    block = s.extrude(root, rectangle(root, 0, 5, 3, 2), new, "one", "20 mm").bodies.item(0)
    one_side(root, rectangle(root, 0.5, 5.5, 1, 1), to(middle), adsk.fusion.FeatureOperations.CutFeatureOperation)
    assert block.isValid

    bar_sketch = root.sketches.add(root.xZConstructionPlane)
    bar_sketch.sketchCurves.sketchCircles.addByCenterRadius(bar_sketch.modelToSketchSpace(pt(6, 0, 3)), 0.6)
    bar = s.extrude(root, bar_sketch.profiles.item(0), new, "symmetric", "30 mm").bodies.item(0)
    wall = [f for f in bar.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]
    # The bar lies above y = 0 and is wider than the rectangle, so the extrude ends on the curved face.
    one_side(root, rectangle(root, 5.8, -1.0, 0.4, 0.5), to(wall))


def run(_context):
    print(r.run_fixture(NAME, build))
