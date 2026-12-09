"""Combine with join and with cut."""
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
    b = s.block(design, 1.5, 0.2, "10 mm", "6 mm", "5 mm", 1.0, 0.6).bodies.item(0)
    _combine(root, a, b, ops.JoinFeatureOperation)
    c = s.block(design, 0.5, 0.2, "6 mm", "6 mm", "20 mm", 0.6, 0.6).bodies.item(0)
    _combine(root, a, c, ops.CutFeatureOperation)


def run(_context):
    print(s.run_fixture(NAME, build))
