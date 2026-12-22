"""Sweeps that SolidCraft cannot build: part of the path, a taper of a square profile and a surface sweep."""
import _runner as r
import _support as s
import _sweeps as w

NAME = "sweep_fallback"


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "lean", "4", "deg")
    w.sweep(root, w.circle_profile(root, 0.0), w.line_path(root, (0, 0), (5, 0)), w.Spec(distance=0.6))
    w.sweep(root, w.square_profile(root, 4.0), w.line_path(root, (0, 4), (5, 4)), w.Spec(taper="lean"))

    w.sweep(root, w.circle_profile(root, 9.0), w.line_path(root, (0, 9), (5, 9)), w.Spec(solid=False))


def run(_context):
    print(r.run_fixture(NAME, build))
