"""Split Body with tools that are not extended, Move of faces and Combine into a new component.

Each case stands on its own part of the X axis, so one case does not change another."""
import math

import _runner as r
import _support as s
from _support import adsk, pt

NAME = "body_options"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    _split_by_line(root, 0.0)
    _split_by_spline(root, 5.0)
    _split_by_sheet(root, 10.0)
    _split_by_solid(design, 15.0)
    _combine_into_component(design, 20.0)
    # The face moves come last, so a move that Fusion's API refuses does not cost the other cases.
    for case, x in ((_move_boss_faces, 30.0), (_move_hole_face, 35.0), (_move_face_in_component, 40.0),
                    (_move_face_by_turn, 45.0), (_move_face_by_xyz, 50.0)):
        try:
            case(design, x)
        except RuntimeError as err:
            print("%s: Fusion refused the face move: %s" % (case.__name__, str(err).strip()))


def _u_body(root, x):
    """A U seen from above: two arms 1 cm wide with a 1 cm gap, 1 cm high."""
    sk = root.sketches.add(root.xYConstructionPlane)
    corners = [(0, 0), (3, 0), (3, 2), (2, 2), (2, 0.5), (1, 0.5), (1, 2), (0, 2)]
    lines = sk.sketchCurves.sketchLines
    first = lines.addByTwoPoints(pt(x + corners[0][0], corners[0][1]), pt(x + corners[1][0], corners[1][1]))
    last = first
    for cx, cy in corners[2:]:
        last = lines.addByTwoPoints(last.endSketchPoint, pt(x + cx, cy))
    lines.addByTwoPoints(last.endSketchPoint, first.startSketchPoint)
    new = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    return s.extrude(root, sk.profiles.item(0), new, "one", "d").bodies.item(0)


def _split(root, body, tool):
    splits = root.features.splitBodyFeatures
    splits.add(splits.createInput(body, tool, False))


def _split_by_line(root, x):
    body = _u_body(root, x)
    sk = root.sketches.add(root.xYConstructionPlane)
    _split(root, body, sk.sketchCurves.sketchLines.addByTwoPoints(pt(x - 0.2, 1.2), pt(x + 1.2, 1.2)))


def _split_by_spline(root, x):
    body = _u_body(root, x)
    sk = root.sketches.add(root.xYConstructionPlane)
    points = s.collection([pt(x - 0.2, 1.2), pt(x + 0.5, 1.4), pt(x + 1.2, 1.2)])
    _split(root, body, sk.sketchCurves.sketchFittedSplines.add(points))


def _split_by_sheet(root, x):
    """A surface body through one arm only."""
    body = _u_body(root, x)
    sk = root.sketches.add(root.xYConstructionPlane)
    line = sk.sketchCurves.sketchLines.addByTwoPoints(pt(x - 0.2, 1.2), pt(x + 1.2, 1.2))
    extrudes = root.features.extrudeFeatures
    inp = extrudes.createInput(root.createOpenProfile(line, False), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    inp.setSymmetricExtent(s.expr("30 mm"), True)
    inp.isSolid = False
    _split(root, body, extrudes.add(inp).bodies.item(0))


def _split_by_solid(design, x):
    """A box that passes through one arm only."""
    root = design.rootComponent
    body = _u_body(root, x)
    tool = s.block(design, s.Rect(x - 0.2, 1.0, s.Size(1.4, "14 mm"), s.Size(0.4, "4 mm")), "30 mm").bodies.item(0)
    _split(root, body, tool)


def _free_move(root, faces, matrix):
    moves = root.features.moveFeatures
    inp = moves.createInput2(s.collection(faces))
    inp.defineAsFreeMove(matrix)
    moves.add(inp)


def _shift(x, y, z):
    matrix = adsk.core.Matrix3D.create()
    matrix.translation = adsk.core.Vector3D.create(x, y, z)
    return matrix


def _move_boss_faces(design, x):
    """Both X faces of a boss move by the same distance."""
    root = design.rootComponent
    base = s.block(design, s.Rect(x, 0, s.Size(2.0, "w"), s.Size(1.0, "h")), "5 mm").bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    s.corner_rectangle(sk, s.Rect(x + 0.2, 0.3, s.Size(0.4, "4 mm"), s.Size(0.4, "4 mm")))
    join = adsk.fusion.FeatureOperations.JoinFeatureOperation
    s.extrude(root, sk.profiles.item(0), join, "one", "d", bodies=[base])
    sides = [f for f in base.faces if f.geometry.objectType == "adsk::core::Plane" and f.boundingBox.maxPoint.z > 0.9
             and f.boundingBox.maxPoint.x - f.boundingBox.minPoint.x < 1e-9 and f.pointOnFace.x < x + 1.0]
    if len(sides) != 2:
        raise ValueError("expected the two X faces of the boss, found %d" % len(sides))
    _free_move(root, sides, _shift(0.2, 0, 0))


def _move_hole_face(design, x):
    """The wall of a round hole moves, so the hole moves."""
    root = design.rootComponent
    base = s.block(design, s.Rect(x, 0, s.Size(2.0, "w"), s.Size(1.0, "h")), "5 mm").bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    s.circle(sk, x + 0.6, 0.5, 0.2)
    cut = adsk.fusion.FeatureOperations.CutFeatureOperation
    s.extrude(root, sk.profiles.item(0), cut, "one", "5 mm", bodies=[base])
    wall = [f for f in base.faces if f.geometry.objectType == "adsk::core::Cylinder"]
    _free_move(root, wall, _shift(0.4, 0, 0))


def _move_face_in_component(design, x):
    """The same move of one face, inside a component of its own."""
    root = design.rootComponent
    comp = root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
    sk = comp.sketches.add(comp.xYConstructionPlane)
    s.corner_rectangle(sk, s.Rect(x, 0))
    new = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    body = s.extrude(comp, sk.profiles.item(0), new, "one", "d").bodies.item(0)
    moves = comp.features.moveFeatures
    inp = moves.createInput2(s.collection([s.face_at(body, "x", "max")]))
    inp.defineAsFreeMove(_shift(0.2, 0, 0))
    moves.add(inp)


def _move_face_by_turn(design, x):
    """The top face of a box turns by 5 degrees about a line along Y through its centre."""
    root = design.rootComponent
    body = s.block(design, s.Rect(x, 0)).bodies.item(0)
    top = s.face_at(body, "z", "max")
    matrix = adsk.core.Matrix3D.create()
    matrix.setToRotation(math.radians(5), adsk.core.Vector3D.create(0, 1, 0), pt(x + 1.0, 0.5, 1.0))
    _free_move(root, [top], matrix)


def _move_face_by_xyz(design, x):
    """One face moves by distances along X, Y and Z, the move type that is not a free move."""
    root = design.rootComponent
    body = s.block(design, s.Rect(x, 0)).bodies.item(0)
    moves = root.features.moveFeatures
    inp = moves.createInput2(s.collection([s.face_at(body, "x", "max")]))
    inp.defineAsTranslateXYZ(s.mm(3), s.mm(0), s.mm(0), True)
    moves.add(inp)


def _combine_into_component(design, x):
    """A join and a cut that each put their result into a new component. The cut keeps its tool."""
    root = design.rootComponent
    combines = root.features.combineFeatures
    ops = adsk.fusion.FeatureOperations
    for offset, operation, keep in ((0.0, ops.JoinFeatureOperation, False), (4.0, ops.CutFeatureOperation, True)):
        left = x + offset
        target = s.block(design, s.Rect(left, 0)).bodies.item(0)
        tool = s.block(design, s.Rect(left + 1.5, 0.2, s.Size(1.0, "10 mm"), s.Size(0.6, "6 mm")), "5 mm").bodies.item(0)
        inp = combines.createInput(target, s.collection([tool]))
        inp.operation = operation
        inp.isKeepToolBodies = keep
        inp.isNewComponent = True
        combines.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
