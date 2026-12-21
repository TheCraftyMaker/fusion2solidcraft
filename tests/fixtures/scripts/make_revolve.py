"""Revolve: a full turn, one side, symmetric, two sides, up to a plane, a join and a cut; the axis is a sketch line, an
origin axis, a straight edge or a cylinder face. The angles of one revolve follow user parameters."""
import _runner as r
import _support as s
from _support import adsk, pt

NAME = "revolve"


def profile_sketch(root, plane, x0, y0=0.0, width=2.0, height=3.0, axis=None):
    """A sketch with one rectangle and, when `axis` is given as two points, a construction line for the axis."""
    sk = root.sketches.add(plane)
    lines = sk.sketchCurves.sketchLines
    lines.addTwoPointRectangle(pt(x0, y0), pt(x0 + width, y0 + height))
    line = None
    if axis:
        line = lines.addByTwoPoints(pt(*axis[0]), pt(*axis[1]))
        line.isConstruction = True
    return sk, line


def revolve(root, sk, axis, operation, extent, bodies=None, solid=True):
    """One revolve of the first profile of `sk`. `extent` is ('one', angle), ('symmetric', angle), ('two', first,
    second) or ('to', entity). Angles are expressions."""
    inp = root.features.revolveFeatures.createInput(sk.profiles.item(0), axis, operation)
    kind = extent[0]
    if kind == "one":
        inp.setAngleExtent(False, s.expr(extent[1]))
    elif kind == "symmetric":
        inp.setAngleExtent(True, s.expr(extent[1]))
    elif kind == "two":
        inp.setTwoSideAngleExtent(s.expr(extent[1]), s.expr(extent[2]))
    elif kind == "to":
        inp.setOneSideToExtent(extent[1])
    if bodies:
        inp.participantBodies = bodies
    if not solid:
        inp.isSolid = False
    return root.features.revolveFeatures.add(inp)


def build(design):
    root = design.rootComponent
    ops = adsk.fusion.FeatureOperations
    xy, xz = root.xYConstructionPlane, root.xZConstructionPlane
    s.user_parameter(design, "turn", "120", "deg")
    s.user_parameter(design, "back", "20", "deg")

    sk, line = profile_sketch(root, xy, 2, axis=((0, -1), (0, 4)))
    ring = revolve(root, sk, line, ops.NewBodyFeatureOperation, ("one", "360 deg")).bodies.item(0)

    sk, line = profile_sketch(root, xy, 2, y0=3, height=1, axis=((0, -1), (0, 6)))
    revolve(root, sk, line, ops.JoinFeatureOperation, ("one", "turn"), bodies=[ring])

    sk, line = profile_sketch(root, xy, 2.5, height=1, width=1, axis=((0, -1), (0, 4)))
    revolve(root, sk, line, ops.CutFeatureOperation, ("one", "90 deg"), bodies=[ring])

    sk, line = profile_sketch(root, xy, 8, axis=((6, -1), (6, 4)))
    revolve(root, sk, line, ops.NewBodyFeatureOperation, ("symmetric", "60 deg"))

    sk, line = profile_sketch(root, xy, 14, axis=((12, -1), (12, 4)))
    revolve(root, sk, line, ops.NewBodyFeatureOperation, ("two", "30 deg", "back"))

    sk, _ = profile_sketch(root, xy, 20)
    revolve(root, sk, root.yConstructionAxis, ops.NewBodyFeatureOperation, ("one", "180 deg"))

    planes = root.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByAngle(root.yConstructionAxis, adsk.core.ValueInput.createByString("45 deg"), xy)
    target = planes.add(plane_input)
    sk, _ = profile_sketch(root, xy, 26)
    revolve(root, sk, root.yConstructionAxis, ops.NewBodyFeatureOperation, ("to", target))

    box_sk = root.sketches.add(xy)
    box_sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(30, 0), pt(32, 2))
    box = s.extrude(root, box_sk.profiles.item(0), ops.NewBodyFeatureOperation, "one", "3 cm").bodies.item(0)
    vertical = [e for e in box.edges if abs(e.startVertex.geometry.x - 30) < 1e-6 and abs(e.startVertex.geometry.y) < 1e-6
                and abs(e.endVertex.geometry.x - 30) < 1e-6 and abs(e.startVertex.geometry.z - e.endVertex.geometry.z) > 1e-6]
    sk, _ = profile_sketch(root, xz, 33, y0=0, height=2)
    revolve(root, sk, vertical[0], ops.NewBodyFeatureOperation, ("one", "90 deg"))

    cyl_sk = root.sketches.add(xy)
    cyl_sk.sketchCurves.sketchCircles.addByCenterRadius(pt(40, 0), 1)
    cylinder = s.extrude(root, cyl_sk.profiles.item(0), ops.NewBodyFeatureOperation, "one", "3 cm").bodies.item(0)
    wall = [f for f in cylinder.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]
    sk, _ = profile_sketch(root, xz, 42, y0=0, height=2)
    revolve(root, sk, wall, ops.NewBodyFeatureOperation, ("one", "90 deg"))


def run(_context):
    print(r.run_fixture(NAME, build))
