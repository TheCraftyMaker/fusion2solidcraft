"""Mirrors of a feature about a construction plane, of a body about an origin plane, and of a body about its own face with
combine. The mid plane follows the parameter w. The second hole makes the mirrored body lopsided, so a mirror about the
wrong plane or a plain copy shows."""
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


def _hole(root, cx, cy, radius):
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(cx, cy), radius)
    return s.extrude(root, sk.profiles.item(0), OPS.CutFeatureOperation, "one", "d")


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    body = s.block(design, anchor=True).bodies.item(0)

    hole = _hole(root, 0.4, 0.3, 0.2)
    _mirror(root, [hole], _mid_plane(root, "w / 2"))
    _hole(root, 0.8, 0.7, 0.1)

    _mirror(root, [body], root.yZConstructionPlane)

    second = s.block(design, s.Rect(0.0, 3.0, s.Size(1.0, "10 mm"), s.Size(0.5, "5 mm")), "5 mm").bodies.item(0)
    _mirror(root, [second], s.face_at(second, "y", "max"), combine=True)


def run(_context):
    print(r.run_fixture(NAME, build))
