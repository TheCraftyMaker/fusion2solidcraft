"""Sweep with a guide surface, which SolidCraft cannot build. The path lies on the guide face."""
import _runner as r
import _support as s
import _sweeps as w

NAME = "sweep_guide"


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "d", "10")
    wall = s.block(design, s.Rect(0.0, 0.0, s.Size(5.0), s.Size(1.0)), "d").bodies.item(0)
    sk, centre = w.on_yz(root, 0.0, 0.5)
    sk.sketchCurves.sketchCircles.addByCenterRadius(centre, 0.3)
    path = w.line_path(root, (0, 0, 0.5), (5, 0, 0.5))
    w.sweep(root, sk.profiles.item(0), path, w.Spec(surface_guide=s.face_at(wall, "y", "min")))


def run(_context):
    print(r.run_fixture(NAME, build))
