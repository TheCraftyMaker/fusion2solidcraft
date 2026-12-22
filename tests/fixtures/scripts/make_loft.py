"""Lofts with free ends: two and three sections, a turned section, a planar face section, sketch point ends and a cut."""
import _loft as lf
import _runner as r
import _support as s
from _support import adsk

NAME = "loft"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)

    bottom = root.sketches.add(root.xYConstructionPlane)
    s.corner_rectangle(bottom, s.Rect(), bottom.originPoint)
    lf.loft(root, [bottom.profiles.item(0), lf.polygon(root, 20, lf.square(1, 0.3))])

    lf.loft(root, [lf.circle(root, 5, 0, 1), lf.circle(root, 5, 15, 0.5), lf.circle(root, 5, 30, 1)])

    lf.loft(root, [lf.polygon(root, 0, lf.square(9, 1)), lf.polygon(root, 20, lf.square(9, 1, 30))])

    base = lf.cylinder(root, 13, 1.5, 0.5)
    lf.loft(root, [base.endFaces.item(0), lf.circle(root, 13, 25, 0.6)], lf.JOIN, bodies=[base.bodies.item(0)])

    lf.loft(root, [lf.polygon(root, 0, lf.square(17, 1)), lf.sketch_point(root, 17, 20)])

    def dome(_input, sections):
        sections[1].setPointTangentEndCondition(adsk.core.ValueInput.createByReal(1.0))

    lf.loft(root, [lf.circle(root, 21, 0, 1), lf.sketch_point(root, 21, 12)], prepare=dome)

    block = lf.cylinder(root, 25, 1.5, 2)
    lf.loft(root, [lf.circle(root, 25, 0, 1), lf.circle(root, 25, 20, 0.4)], lf.CUT, bodies=[block.bodies.item(0)])


def run(_context):
    print(r.run_fixture(NAME, build))
