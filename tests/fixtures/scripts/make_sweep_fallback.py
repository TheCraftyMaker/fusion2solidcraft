"""Sweeps that SolidCraft cannot build: part of the path, a taper of a square profile, a guide surface and a surface
sweep."""
import _runner as r
import _support as s
import _sweeps as w

NAME = "sweep_fallback"


def build(design):
    root = design.rootComponent
    w.sweep(root, w.circle_profile(root, 0.0), w.line_path(root, (0, 0), (5, 0)), w.Spec(distance=0.6))
    w.sweep(root, w.square_profile(root, 4.0), w.line_path(root, (0, 4), (5, 4)), w.Spec(taper="4 deg"))

    wall = s.block(design, s.Rect(0.0, 9.0, s.Size(5.0), s.Size(1.0)), "1 cm").bodies.item(0)
    face = s.face_at(wall, "y", "min")
    w.sweep(root, w.circle_profile(root, 8.5), w.line_path(root, (0, 8.5), (5, 8.5)), w.Spec(surface_guide=face))

    w.sweep(root, w.circle_profile(root, 14.0), w.line_path(root, (0, 14), (5, 14)), w.Spec(solid=False))


def run(_context):
    print(r.run_fixture(NAME, build))
