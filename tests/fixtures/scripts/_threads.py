"""What the thread fixtures share: pins and bores to thread, and the call that adds a thread feature."""
from typing import NamedTuple, Optional

import _hole
import _support as s
from _support import adsk

METRIC = "ISO Metric profile"


class Spec(NamedTuple):
    """The thread as Fusion names it, its side and hand, modeled or cosmetic, and a length from one end or full."""

    kind: str = METRIC
    designation: str = "M6x1"
    clazz: str = "6g"
    internal: bool = False
    right: bool = True
    modeled: bool = False
    length: Optional[str] = None
    offset: str = "0 mm"
    high: bool = True


def pin(design, x, diameter_mm=6.0, height="20 mm", plane=None):
    """A pin at x cm, along Z or across the plane given. Returns its cylindrical face."""
    root = design.rootComponent
    sketch = root.sketches.add(plane or root.xYConstructionPlane)
    s.circle(sketch, x, 0.0, diameter_mm / 20)
    body = s.extrude(root, sketch.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
                     "one", height).bodies.item(0)
    return round_face(body)


def round_face(body):
    return [f for f in body.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]


def bore(design, n, depth):
    """A hole of the tap drill of M6 in the n-th block of _hole, `depth` deep. Returns its cylindrical face."""
    body = _hole.block(design, n)
    hole = _hole.simple(design, "4.917 mm")
    _hole.at_point(body, hole, 4.0 * n + 1.0)
    _hole.add(design, hole, depth=depth)
    return round_face(body)


def thread(design, faces, spec=Spec()):
    info = adsk.fusion.ThreadInfo.create(False, spec.internal, spec.kind, spec.designation, spec.clazz, spec.right)
    features = design.rootComponent.features.threadFeatures
    inp = features.createInput(s.collection(faces), info)
    # The input takes its hand from here, not from the ThreadInfo.
    inp.isRightHanded = spec.right
    inp.isModeled = spec.modeled
    inp.isFullLength = spec.length is None
    if spec.length is not None:
        inp.threadLength = s.expr(spec.length)
        inp.threadOffset = s.expr(spec.offset)
        locations = adsk.fusion.ThreadLocations
        inp.threadLocation = locations.HighEndThreadLocation if spec.high else locations.LowEndThreadLocation
    return features.add(inp)
