"""Sweep paths: on both sides of the profile, across two sketches and along a body edge. Also a face profile and a
cut."""
import _runner as r
import _support as s
import _sweeps as w
from _support import adsk, pt

NAME = "sweep_path"


def build(design):
    root = design.rootComponent
    ops = adsk.fusion.FeatureOperations
    s.user_parameter(design, "d", "10")

    w.sweep(root, w.circle_profile(root, 0.0), w.line_path(root, (-2, 0), (3, 0)))

    first = w.line_sketch(root, (0, 4), (3, 4))
    second = w.line_sketch(root, (3, 4), (5, 5.5))
    w.sweep(root, w.circle_profile(root, 4.0), w.curves_path([first, second]))

    block = s.block(design, s.Rect(0.0, -6.0, s.Size(4.0), s.Size(2.0)), "d").bodies.item(0)
    edge = s.edge_along(block, "x", y=-6.0, z=1.0)
    sk = root.sketches.add(root.yZConstructionPlane)
    sk.sketchCurves.sketchCircles.addByCenterRadius(sk.modelToSketchSpace(pt(0, -6.0, 1.0)), 0.3)
    w.sweep(root, sk.profiles.item(0), root.features.createPath(edge, False),
            w.Spec(operation=ops.JoinFeatureOperation, bodies=[block]))

    groove, centre = w.on_yz(root, -5.0, 1.0)
    groove.sketchCurves.sketchCircles.addByCenterRadius(centre, 0.3)
    w.sweep(root, groove.profiles.item(0), w.line_path(root, (0, -5.0, 1.0), (4, -5.0, 1.0)),
            w.Spec(operation=ops.CutFeatureOperation, bodies=[block]))

    end = s.face_at(block, "x", "max")
    w.sweep(root, end, w.line_path(root, (4, -5.0, 0.5), (7, -5.0, 0.5)))


def run(_context):
    print(r.run_fixture(NAME, build))
