"""A component with a body, placed by two occurrences with a translation and with a rotation."""
import math

import _runner as r
import _support as s
from _support import adsk

NAME = "components"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    first = root.occurrences.addNewComponent(_transform(3.0, 0.0, 0.0))
    comp = first.component
    comp.name = "Support"
    sk = comp.sketches.add(comp.xYConstructionPlane)
    s.corner_rectangle(sk, s.Rect(0, 0, s.Size(2, "w"), s.Size(1, "h")), sk.originPoint)
    s.extrude(comp, sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one", "d")
    root.occurrences.addExistingComponent(comp, _transform(0.0, 4.0, 0.0, math.pi / 2))


def _transform(x, y, z, angle=0.0):
    m = adsk.core.Matrix3D.create()
    if angle:
        m.setToRotation(angle, adsk.core.Vector3D.create(0, 0, 1), adsk.core.Point3D.create(0, 0, 0))
    m.translation = adsk.core.Vector3D.create(x, y, z)
    return m


def run(_context):
    print(r.run_fixture(NAME, build))
