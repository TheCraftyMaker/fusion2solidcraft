"""Suppressed timeline items: a join extrude, a sketch with nothing on it, and a sketch with the join extrude that uses it.

Fusion gives no result bodies for a suppressed feature. Item order: 0 Sketch, 1 Extrude (base body), 2 Sketch, 3 Extrude
(suppressed), 4 Sketch (suppressed), 5 Sketch and 6 Extrude (both suppressed)."""
import _runner as r
import _support as s
from _support import adsk

NAME = "timeline"


def _join(root, sketch, depth):
    ops = adsk.fusion.FeatureOperations
    return s.extrude(root, sketch.profiles.item(0), ops.JoinFeatureOperation, "one", depth)


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.block(design, anchor=True)

    sk = root.sketches.add(root.xYConstructionPlane)
    s.corner_rectangle(sk, s.Rect(1.5, 0, s.Size(1, "10 mm"), s.Size(1, "10 mm")))
    _join(root, sk, "5 mm").name = "Suppressed join"

    sk = root.sketches.add(root.xYConstructionPlane)
    s.corner_rectangle(sk, s.Rect(0.2, 0.2, s.Size(0.5, "5 mm"), s.Size(0.5, "5 mm")))
    sk.name = "Suppressed sketch"

    sk = root.sketches.add(root.xYConstructionPlane)
    s.corner_rectangle(sk, s.Rect(0, 0, s.Size(0.5, "5 mm"), s.Size(0.5, "5 mm")))
    sk.name = "Sketch of a suppressed join"
    _join(root, sk, "15 mm").name = "Join on a suppressed sketch"

    # Fusion suppresses the features of a suppressed sketch with it. Each item is set in any case, features first.
    items = [root.features.extrudeFeatures.itemByName(n).timelineObject
             for n in ("Suppressed join", "Join on a suppressed sketch")]
    items += [root.sketches.itemByName(n).timelineObject for n in ("Suppressed sketch", "Sketch of a suppressed join")]
    for item in items:
        item.isSuppressed = True


def run(_context):
    print(r.run_fixture(NAME, build))
