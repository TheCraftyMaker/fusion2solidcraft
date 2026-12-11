"""Combine with join and with cut."""
import _runner as r
import _support as s
from _support import adsk

NAME = "combine"


def _combine(root, target, tool, operation):
    feats = root.features.combineFeatures
    inp = feats.createInput(target, s.collection([tool]))
    inp.operation = operation
    inp.isKeepToolBodies = False
    return feats.add(inp)


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    ops = adsk.fusion.FeatureOperations
    a = s.block(design, anchor=True).bodies.item(0)
    b = s.block(design, s.Rect(1.5, 0.2, s.Size(1.0, "10 mm"), s.Size(0.6, "6 mm")), "5 mm").bodies.item(0)
    _combine(root, a, b, ops.JoinFeatureOperation)
    c = s.block(design, s.Rect(0.5, 0.2, s.Size(0.6, "6 mm"), s.Size(0.6, "6 mm")), "20 mm").bodies.item(0)
    _combine(root, a, c, ops.CutFeatureOperation)


def run(_context):
    print(r.run_fixture(NAME, build))
