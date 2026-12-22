"""Hole placements: at sketch points, at the centre of a circle, on an edge, offset from edges, and with the direction
turned round. Each hole is on its own block, so each one can be checked on its own."""
import _runner as r
import _support as s
from _hole import HEIGHT, add, block, simple, top
from _support import adsk, pt

NAME = "hole_place"


def sketch_holes(design):
    """Block 6: two sketch points on its top face. Block 7: one sketch point of a sketch half way down the block."""
    s.user_parameter(design, "deep", "5")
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
    add(design, hole, "deep")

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
    sketch_holes(design)
    edge_holes(design)
    turned_holes(design)


def run(_context):
    print(r.run_fixture(NAME, build))
