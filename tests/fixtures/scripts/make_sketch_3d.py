"""3D sketch curves: lines and a fitted spline that leave the sketch plane, and a circle in the plane that is extruded."""
import _runner as r
import _sketch as k
import _support as s

NAME = "sketch_3d"


def build(design):
    s.user_parameter(design, "thick", "2 mm")
    sk = k.new_sketch(design, "Space")
    curves = sk.sketchCurves
    first = curves.sketchLines.addByTwoPoints(s.pt(0, 0, 0), s.pt(2, 0, 1))
    curves.sketchLines.addByTwoPoints(first.endSketchPoint, s.pt(2, 2, 2))
    curves.sketchFittedSplines.add(s.collection([s.pt(4, 0, 0), s.pt(5, 1, 0.8), s.pt(6, 0, 1.5), s.pt(7, 1, 0.5)]))
    curves.sketchCircles.addByCenterRadius(s.pt(9, 0, 0), 0.5)
    k.raise_region(design, sk, height="thick")


def run(_context):
    print(r.run_fixture(NAME, build))
