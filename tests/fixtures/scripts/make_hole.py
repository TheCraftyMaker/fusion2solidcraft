"""Holes: simple, counterbore and countersink; blind with a tip, flat, through all and to a face; at a point on a face, at
sketch points, at the centre of a circle, on an edge, offset from edges, and with the direction turned round. Each hole
is on its own block, so each one can be checked on its own."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "hole"
SIDE = 2.0
HEIGHT = 1.0


def block(design, n):
    """A SIDE x SIDE x HEIGHT cm block in the n-th place along X. Returns its body."""
    return s.block(design, s.Rect(4.0 * n, 0.0, s.Size(SIDE), s.Size(SIDE)), "1 cm").bodies.item(0)


def holes(design):
    return design.rootComponent.features.holeFeatures


def top(body):
    return s.face_at(body, "z", "max")


def at_point(body, hole, x, y=1.0):
    """Puts `hole` at (x, y) cm on the top face of `body`."""
    hole.setPositionByPoint(top(body), pt(x, y, HEIGHT))
    hole.participantBodies = [body]


def simple(design, diameter="4 mm"):
    return holes(design).createSimpleInput(s.expr(diameter))


def add(design, hole, depth=None, tip=None):
    if depth:
        hole.setDistanceExtent(s.expr(depth))
    if tip:
        hole.tipAngle = s.expr(tip)
    return holes(design).add(hole)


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
    hole.setAllExtent(adsk.fusion.ExtentDirections.NegativeExtentDirection)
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


def sketch_holes(design):
    """Block 6: two sketch points on its top face. Block 7: one sketch point of a sketch half way down the block."""
    root = design.rootComponent
    body = block(design, 6)
    sketch = root.sketches.add(top(body))
    local = sketch.modelToSketchSpace
    points = sketch.sketchPoints
    first = points.add(local(pt(24.5, 0.5, HEIGHT)))
    second = points.add(local(pt(25.5, 1.5, HEIGHT)))
    hole = simple(design)
    hole.setPositionBySketchPoints(s.collection([first, second]))
    hole.participantBodies = [body]
    add(design, hole, "5 mm")

    body = block(design, 7)
    plane_input = root.constructionPlanes.createInput()
    plane_input.setByOffset(root.xYConstructionPlane, s.expr("5 mm"))
    middle = root.constructionPlanes.add(plane_input)
    sketch = root.sketches.add(middle)
    point = sketch.sketchPoints.add(sketch.modelToSketchSpace(pt(29.0, 1.0, 0.5)))
    hole = simple(design)
    hole.setPositionBySketchPoint(point)
    hole.participantBodies = [body]
    add(design, hole, "3 mm")


def edge_holes(design):
    """Block 8: offsets from two edges. Block 9: on the middle of an edge. Block 10: the centre of a round boss."""
    body = block(design, 8)
    face = top(body)
    front = s.edge_along(body, "x", y=0.0, z=HEIGHT)
    left = s.edge_along(body, "y", x=32.0, z=HEIGHT)
    hole = simple(design)
    hole.setPositionByPlaneAndOffsets(face, pt(32.5, 0.7, HEIGHT), front, s.expr("7 mm"), left, s.expr("5 mm"))
    hole.participantBodies = [body]
    add(design, hole, "5 mm")

    body = block(design, 9)
    hole = simple(design)
    hole.setPositionOnEdge(top(body), s.edge_along(body, "x", y=0.0, z=HEIGHT),
                           adsk.fusion.HoleEdgePositions.EdgeMidPointPosition)
    hole.participantBodies = [body]
    add(design, hole, "5 mm")

    root = design.rootComponent
    sketch = root.sketches.add(root.xYConstructionPlane)
    sketch.sketchCurves.sketchCircles.addByCenterRadius(pt(41.0, 1.0), 1.0)
    boss = s.extrude(root, sketch.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one",
                     "1 cm").bodies.item(0)
    face = top(boss)
    hole = simple(design)
    hole.setPositionAtCenter(face, face.edges.item(0))
    hole.participantBodies = [boss]
    add(design, hole, "5 mm")


def turned_holes(design):
    """Block 11: a hole in a side face. Block 12: a hole with the direction turned round from a plane under it."""
    body = block(design, 11)
    face = s.face_at(body, "y", "min")
    hole = simple(design)
    hole.setPositionByPoint(face, pt(45.0, 0.0, 0.5))
    hole.participantBodies = [body]
    add(design, hole, "6 mm")

    root = design.rootComponent
    body = block(design, 12)
    plane_input = root.constructionPlanes.createInput()
    plane_input.setByOffset(root.xYConstructionPlane, s.expr("-3 mm"))
    below = root.constructionPlanes.add(plane_input)
    sketch = root.sketches.add(below)
    point = sketch.sketchPoints.add(sketch.modelToSketchSpace(pt(49.0, 1.0, -0.3)))
    hole = simple(design)
    hole.setPositionBySketchPoint(point)
    hole.isDefaultDirection = False
    hole.participantBodies = [body]
    add(design, hole, "8 mm")


def build(design):
    face_holes(design)
    to_face(design)
    sketch_holes(design)
    edge_holes(design)
    turned_holes(design)


def run(_context):
    print(r.run_fixture(NAME, build))
