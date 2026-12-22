"""Loft end conditions: a direction at 0 and 30 degrees, with another weight, and a tangent and a smooth section.

Fusion gives a tangent or smooth end only to a section of body edges, which the API takes as a path."""
import _loft as lf
import _runner as r
import _support as s
from _support import adsk

NAME = "loft_ends"


def real(value):
    return adsk.core.ValueInput.createByReal(value)


def direction(which, angle_deg, weight):
    """Sets the direction condition of the sections with these numbers."""
    def prepare(_input, sections):
        for n in which:
            sections[n].setDirectionEndCondition(adsk.core.ValueInput.createByString("%s deg" % angle_deg), real(weight))
    return prepare


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "base_dia", "20")
    for x, which, angle, weight in ((0, (0, 1), 0, 1.0), (5, (0,), 30, 1.0), (10, (0,), 0, 2.0), (15, (1,), -20, 1.5)):
        lf.loft(root, [lf.circle(root, x, 0, 1, "base_dia"), lf.circle(root, x, 20, 0.5)], prepare=direction(which, angle, weight))

    def tangent(_input, sections):
        sections[0].setTangentEndCondition(real(1.0))

    def smooth(_input, sections):
        sections[0].setSmoothEndCondition(real(1.0))

    for x, prepare in ((20, tangent), (25, smooth)):
        base = lf.cylinder(root, x, 1, 1)
        rim = root.features.createPath(base.endFaces.item(0).edges.item(0), False)
        lf.loft(root, [rim, lf.circle(root, x, 30, 0.5)], lf.JOIN, prepare, [base.bodies.item(0)])


def run(_context):
    print(r.run_fixture(NAME, build))
