"""Mirrors of a feature about a construction plane, of a body about an origin plane, and of a body about its own face with
combine. The mid plane follows the parameter w."""
import _runner as r
import _support as s
from _support import adsk

NAME = "mirror"
OPS = adsk.fusion.FeatureOperations


def _mirror(root, entities, plane, combine=False):
    feats = root.features.mirrorFeatures
    inp = feats.createInput(s.collection(entities), plane)
    inp.isCombine = combine
    return feats.add(inp)


def _mid_plane(root, offset):
    planes = root.constructionPlanes
    inp = planes.createInput()
    inp.setByOffset(root.yZConstructionPlane, s.expr(offset))
    return planes.add(inp)


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    body = s.block(design, anchor=True).bodies.item(0)

    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(0.4, 0.5), 0.2)
    hole = s.extrude(root, sk.profiles.item(0), OPS.CutFeatureOperation, "one", "d")
    _mirror(root, [hole], _mid_plane(root, "w / 2"))

    _mirror(root, [body], root.yZConstructionPlane)

    second = s.block(design, s.Rect(0.0, 3.0, s.Size(1.0, "10 mm"), s.Size(0.5, "5 mm")), "5 mm").bodies.item(0)
    _mirror(root, [second], s.face_at(second, "y", "max"), combine=True)


def run(_context):
    print(r.run_fixture(NAME, build))
