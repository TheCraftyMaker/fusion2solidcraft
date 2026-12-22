"""Revolve: a full turn, one side, symmetric, two sides, up to a plane or a face, a join and a cut; the axis is a sketch
line, an origin or construction axis, a straight edge or a cylinder face. The angles of one revolve follow user parameters."""
from typing import NamedTuple, Optional

import _runner as r
import _support as s
from _support import adsk, pt

NAME = "revolve"


class Spec(NamedTuple):
    """How one revolve is made. `axis` is the entity to turn about. `extent` is ('one', angle), ('symmetric', angle),
    ('two', first, second) or ('to', entity); angles are expressions."""

    axis: object
    operation: object
    extent: tuple
    bodies: Optional[list] = None
    solid: bool = True


def profile_sketch(root, plane, rect, axis=None):
    """A sketch with one rectangle and, when `axis` is given as two points, a construction line for the axis."""
    sk = root.sketches.add(plane)
    lines = sk.sketchCurves.sketchLines
    lines.addTwoPointRectangle(pt(rect.x0, rect.y0), pt(rect.x0 + rect.width.cm, rect.y0 + rect.height.cm))
    line = None
    if axis:
        line = lines.addByTwoPoints(pt(*axis[0]), pt(*axis[1]))
        line.isConstruction = True
    return sk, line


def block(x0, y0=0.0, width=2.0, height=3.0):
    return s.Rect(x0, y0, s.Size(width), s.Size(height))


def revolve(root, sk, spec):
    """One revolve of the first profile of `sk`."""
    inp = root.features.revolveFeatures.createInput(sk.profiles.item(0), spec.axis, spec.operation)
    kind = spec.extent[0]
    if kind == "one":
        inp.setAngleExtent(False, s.expr(spec.extent[1]))
    elif kind == "symmetric":
        inp.setAngleExtent(True, s.expr(spec.extent[1]))
    elif kind == "two":
        inp.setTwoSideAngleExtent(s.expr(spec.extent[1]), s.expr(spec.extent[2]))
    elif kind == "to":
        inp.setOneSideToExtent(spec.extent[1])
    if spec.bodies:
        inp.participantBodies = spec.bodies
    if not spec.solid:
        inp.isSolid = False
    return root.features.revolveFeatures.add(inp)


def build(design):
    root = design.rootComponent
    ops = adsk.fusion.FeatureOperations
    new, join, cut = ops.NewBodyFeatureOperation, ops.JoinFeatureOperation, ops.CutFeatureOperation
    xy, xz = root.xYConstructionPlane, root.xZConstructionPlane
    y_axis = root.yConstructionAxis
    s.user_parameter(design, "turn", "120", "deg")
    s.user_parameter(design, "back", "20", "deg")

    sk, line = profile_sketch(root, xy, block(2), axis=((0, -1), (0, 4)))
    ring = revolve(root, sk, Spec(line, new, ("one", "360 deg"))).bodies.item(0)

    sk, line = profile_sketch(root, xy, block(2, y0=3, height=1), axis=((0, -1), (0, 6)))
    revolve(root, sk, Spec(line, join, ("one", "turn"), [ring]))

    sk, line = profile_sketch(root, xy, block(2.5, width=1, height=1), axis=((0, -1), (0, 4)))
    revolve(root, sk, Spec(line, cut, ("one", "90 deg"), [ring]))

    sk, line = profile_sketch(root, xy, block(8), axis=((6, -1), (6, 4)))
    revolve(root, sk, Spec(line, new, ("symmetric", "60 deg")))

    sk, line = profile_sketch(root, xy, block(14), axis=((12, -1), (12, 4)))
    revolve(root, sk, Spec(line, new, ("two", "30 deg", "back")))

    sk, _ = profile_sketch(root, xy, block(20))
    revolve(root, sk, Spec(y_axis, new, ("one", "180 deg")))

    planes = root.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByAngle(y_axis, adsk.core.ValueInput.createByString("45 deg"), xy)
    target = planes.add(plane_input)
    sk, _ = profile_sketch(root, xy, block(26))
    revolve(root, sk, Spec(y_axis, new, ("to", target)))

    box_sk = root.sketches.add(xy)
    box_sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(30, 0), pt(32, 2))
    box = s.extrude(root, box_sk.profiles.item(0), new, "one", "3 cm").bodies.item(0)
    vertical = [e for e in box.edges if abs(e.startVertex.geometry.x - 30) < 1e-6 and abs(e.startVertex.geometry.y) < 1e-6
                and abs(e.endVertex.geometry.x - 30) < 1e-6 and abs(e.startVertex.geometry.z - e.endVertex.geometry.z) > 1e-6]
    sk, _ = profile_sketch(root, xz, block(33, height=2))
    revolve(root, sk, Spec(vertical[0], new, ("one", "90 deg")))

    cyl_sk = root.sketches.add(xy)
    cyl_sk.sketchCurves.sketchCircles.addByCenterRadius(pt(40, 0), 1)
    cylinder = s.extrude(root, cyl_sk.profiles.item(0), new, "one", "3 cm").bodies.item(0)
    wall = [f for f in cylinder.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]
    sk, _ = profile_sketch(root, xz, block(42, height=2))
    revolve(root, sk, Spec(wall, new, ("one", "90 deg")))

    offset_input = planes.createInput()
    offset_input.setByOffset(root.yZConstructionPlane, adsk.core.ValueInput.createByString("50 cm"))
    offset = planes.add(offset_input)
    axis_input = root.constructionAxes.createInput()
    axis_input.setByTwoPlanes(offset, xy)
    named_axis = root.constructionAxes.add(axis_input)
    sk, _ = profile_sketch(root, xy, block(52))
    revolve(root, sk, Spec(named_axis, new, ("one", "90 deg")))

    # A face behind the revolve, then a face ahead of it. Fusion turns to the plane of the face in both cases.
    for y0, near, far in ((1, 44, 50), (6, -50, -44)):
        wall_sk = root.sketches.add(xz)
        wall_sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(-3, near), pt(0, far))
        stop = s.extrude(root, wall_sk.profiles.item(0), new, "symmetric", "20 cm").bodies.item(0)
        sk, _ = profile_sketch(root, xy, block(46, y0=y0))
        revolve(root, sk, Spec(y_axis, new, ("to", s.face_at(stop, "x", "max"))))


def run(_context):
    print(r.run_fixture(NAME, build))
