"""A closed fitted spline, a fitted spline with a line and a smooth constraint, and a conic. Each region is extruded."""
import _runner as r
import _sketch as k
import _support as s

NAME = "sketch_splines"


def _closed(design):
    sk = k.new_sketch(design, "Closed")
    spline = sk.sketchCurves.sketchFittedSplines.add(s.collection([s.pt(*c) for c in ((0, 0), (2, 0.4), (2.4, 1.8), (0.6, 1.5))]))
    spline.isClosed = True
    k.raise_region(design, sk, height="thick")


def _smooth(design):
    sk = k.new_sketch(design, "Smooth")
    curves = sk.sketchCurves
    base = k.polyline(sk, (7, 1), (7, 0), (4, 0), (4, 1))
    spline = curves.sketchFittedSplines.add(s.collection([base[-1].endSketchPoint, s.pt(5, 1.8), s.pt(6, 1.4), base[0].startSketchPoint]))
    sk.geometricConstraints.addSmooth(spline, base[-1])
    k.raise_region(design, sk, height="thick")


def _conic(design):
    sk = k.new_sketch(design, "Conic")
    base = k.polyline(sk, (9, 0), (12, 0))[0]
    sk.sketchCurves.sketchConicCurves.add(base.startSketchPoint, base.endSketchPoint, s.pt(10, 2.5), 0.65)
    k.raise_region(design, sk, height="thick")


def build(design):
    s.user_parameter(design, "thick", "2 mm")
    _closed(design)
    _smooth(design)
    _conic(design)


def run(_context):
    print(r.run_fixture(NAME, build))
