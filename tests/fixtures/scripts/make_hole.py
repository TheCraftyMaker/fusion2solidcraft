"""Hole types and extents: simple, counterbore and countersink; blind with a tip, flat, through all, and to a plane or a face.
Each hole is on its own block at a point on the top face, so each one can be checked on its own."""
import _runner as r
import _support as s
from _hole import add, at_point, block, holes, simple
from _support import adsk

NAME = "hole"


def face_holes(design):
    """Holes at a point on the top face of blocks 0 to 4."""
    s.user_parameter(design, "bore", "4")
    s.user_parameter(design, "deep", "5")

    body = block(design, 0)
    hole = simple(design, "bore")
    at_point(body, hole, 1.0)
    add(design, hole, "deep")

    body = block(design, 1)
    hole = simple(design)
    at_point(body, hole, 5.0)
    add(design, hole, "5 mm", "180 deg")

    body = block(design, 2)
    hole = holes(design).createCounterboreInput(s.expr("4 mm"), s.expr("8 mm"), s.expr("3 mm"))
    at_point(body, hole, 9.0)
    add(design, hole, "8 mm")

    body = block(design, 3)
    hole = holes(design).createCountersinkInput(s.expr("4 mm"), s.expr("8 mm"), s.expr("90 deg"))
    at_point(body, hole, 13.0)
    add(design, hole, "8 mm")

    body = block(design, 4)
    hole = simple(design)
    at_point(body, hole, 17.0)
    hole.setAllExtent(adsk.fusion.ExtentDirections.PositiveExtentDirection)
    add(design, hole)


def to_face(design):
    """Block 5: a hole that goes to a construction plane, and one that goes to the bottom face."""
    body = block(design, 5)
    root = design.rootComponent
    plane_input = root.constructionPlanes.createInput()
    plane_input.setByOffset(root.xYConstructionPlane, s.expr("4 mm"))
    plane = root.constructionPlanes.add(plane_input)
    for x, target in ((20.6, plane), (21.4, s.face_at(body, "z", "min"))):
        hole = simple(design)
        at_point(body, hole, x)
        hole.setOneSideToExtent(target, False)
        add(design, hole)


def build(design):
    face_holes(design)
    to_face(design)


def run(_context):
    print(r.run_fixture(NAME, build))
