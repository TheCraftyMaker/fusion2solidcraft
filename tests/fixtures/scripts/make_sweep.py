"""Sweep: perpendicular and parallel orientation, twist both ways along the path, taper, a path on both sides of the
profile, a path of two sketches, a path of body edges, a face profile and a cut."""
import _runner as r
import _support as s
import _sweeps as w
from _support import adsk, pt

NAME = "sweep"
ITEMS = ("bend", "offset", "parallel", "twist", "twist_back", "twist_bend", "taper", "taper_back", "middle", "two_sketches")


def build(design):
    root = design.rootComponent
    ops = adsk.fusion.FeatureOperations
    s.user_parameter(design, "turn", "-25", "deg")
    band = {name: 4.0 * n for n, name in enumerate(ITEMS)}

    y = band["bend"]
    w.sweep(root, w.circle_profile(root, y), w.curves_path(w.bend(root, y)))
    y = band["offset"]
    w.sweep(root, w.square_profile(root, y, half=0.3, shift=0.5), w.curves_path(w.bend(root, y)))
    y = band["parallel"]
    w.sweep(root, w.square_profile(root, y), w.curves_path(w.bend(root, y, turn=45.0)), w.Spec(parallel=True))

    y = band["twist"]
    w.sweep(root, w.square_profile(root, y), w.line_path(root, (0, y), (5, y)), w.Spec(twist="30 deg"))
    y = band["twist_back"]
    w.sweep(root, w.square_profile(root, y), w.line_path(root, (5, y), (0, y)), w.Spec(twist="30 deg"))
    y = band["twist_bend"]
    w.sweep(root, w.square_profile(root, y), w.curves_path(w.bend(root, y)), w.Spec(twist="turn"))

    y = band["taper"]
    w.sweep(root, w.circle_profile(root, y), w.line_path(root, (0, y), (5, y)), w.Spec(taper="4 deg"))
    y = band["taper_back"]
    w.sweep(root, w.circle_profile(root, y), w.line_path(root, (5, y), (0, y)), w.Spec(taper="-2 deg"))

    y = band["middle"]
    w.sweep(root, w.circle_profile(root, y), w.line_path(root, (-2, y), (3, y)))

    y = band["two_sketches"]
    first = w.line_sketch(root, (0, y), (3, y))
    second = w.line_sketch(root, (3, y), (5, y + 1.5))
    w.sweep(root, w.circle_profile(root, y), w.curves_path([first, second]))

    block = s.block(design, s.Rect(0.0, -6.0, s.Size(4.0), s.Size(2.0)), "1 cm").bodies.item(0)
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
