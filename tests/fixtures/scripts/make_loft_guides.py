"""Lofts along one rail, two rails and a centerline, and a closed loft."""
import _loft as lf
import _runner as r
import _support as s
from _support import adsk

NAME = "loft_guides"


def spline(root, points):
    """A fitted spline through world points in cm on the XZ plane (y is 0)."""
    sk = root.sketches.add(root.xZConstructionPlane)
    fit = adsk.core.ObjectCollection.create()
    for x, z in points:
        fit.add(lf.in_sketch(sk, x, 0, z))
    return sk.sketchCurves.sketchFittedSplines.add(fit)


def arc(root, start, middle, end):
    """An arc through world (x, z) points in cm on the XZ plane. SolidCraft takes a centerline of lines and arcs only."""
    sk = root.sketches.add(root.xZConstructionPlane)
    points = [lf.in_sketch(sk, x, 0, z) for x, z in (start, middle, end)]
    return sk.sketchCurves.sketchArcs.addByThreePoints(*points)


def circles(root, x):
    return [lf.circle(root, x, 0, 1, "base_dia"), lf.circle(root, x, 30, 0.5)]


def rails(*curves):
    def prepare(loft_input, _sections):
        for curve in curves:
            loft_input.centerLineOrRails.addRail(curve)
    return prepare


def ring_circle(root, plane, x, y):
    """A circle of radius 0.3 cm about (x, y, 0) on a plane through the Z axis."""
    sk = root.sketches.add(plane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(lf.in_sketch(sk, x, y, 0), 0.3)
    return sk.profiles.item(0)


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "base_dia", "20")

    lf.loft(root, circles(root, 0), prepare=rails(spline(root, ((1, 0), (1.3, 1.5), (0.5, 3)))))

    lf.loft(root, circles(root, 5), prepare=rails(spline(root, ((6, 0), (6.3, 1.5), (5.5, 3))),
                                                  spline(root, ((4, 0), (3.7, 1.5), (4.5, 3)))))

    center = arc(root, (10, 0), (10.6, 1.5), (10, 3))

    def along(loft_input, _sections):
        loft_input.centerLineOrRails.addCenterLine(center)

    lf.loft(root, circles(root, 10), prepare=along)

    xz, yz = root.xZConstructionPlane, root.yZConstructionPlane
    ring = [ring_circle(root, xz, 2, 0), ring_circle(root, yz, 0, 2), ring_circle(root, xz, -2, 0),
            ring_circle(root, yz, 0, -2)]

    def closed(loft_input, _sections):
        loft_input.isClosed = True

    lf.loft(root, ring, prepare=closed)


def run(_context):
    print(r.run_fixture(NAME, build))
