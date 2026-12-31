"""Constraints and dimensions to a surface outside the sketch: a point and a line on a plane, a line parallel to a plane, a line
at right angles to a face, and the distances of a point and a line to a plane."""
import _runner as r
import _sketch as k
import _support as s

NAME = "sketch_surface"


def build(design):
    s.user_parameter(design, "thick", "20 mm")
    root = design.rootComponent
    base = k.new_sketch(design, "Base")
    s.corner_rectangle(base, s.Rect(0, 0, s.Size(2), s.Size(2)), base.originPoint)
    body = k.raise_region(design, base, height="thick").bodies.item(0)
    wall = s.face_at(body, "x", "max")

    sk = k.new_sketch(design, "ToSurface")
    gc, dims = sk.geometricConstraints, sk.sketchDimensions
    lines = [k.polyline(sk, *ends)[0] for ends in (((3, 0), (4, 1)), ((2, 3), (2, 4)), ((3, 3), (3, 4)), ((2.5, 5), (4, 5)),
                                                   ((5, 0), (5, 2)))]
    gc.addCoincidentToSurface(lines[0].startSketchPoint, root.yZConstructionPlane)
    gc.addLineOnPlanarSurface(lines[1], wall)
    gc.addLineParallelToPlanarSurface(lines[2], wall)
    gc.addPerpendicularToSurface(lines[3], wall)
    dims.addDistanceBetweenPointAndSurfaceDimension(lines[0].endSketchPoint, wall)
    gc.addLineParallelToPlanarSurface(lines[4], wall)
    dims.addDistanceBetweenLineAndPlanarSurfaceDimension(lines[4], wall)


def run(_context):
    print(r.run_fixture(NAME, build))
