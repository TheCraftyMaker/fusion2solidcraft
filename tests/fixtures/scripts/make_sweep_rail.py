"""Sweep with a guide rail: the rail scales the profile, stretches it, or only turns it (no scaling)."""
import _runner as r
import _support as s
import _sweeps as w

NAME = "sweep_rail"


def rail(root, y):
    """A rail that starts on the edge of the profile and moves away from the path."""
    return w.line_path(root, (0, y + 0.4), (5, y + 1.2))


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "dia", "8")
    for n, scaling in enumerate(("SweepProfileScaleOption", "SweepProfileStretchOption", "SweepProfileNoScalingOption")):
        y = 5.0 * n
        profile = w.circle_profile(root, y, diameter="dia") if n == 0 else w.square_profile(root, y)
        w.sweep(root, profile, w.line_path(root, (0, y), (5, y)), w.Spec(rail=rail(root, y), scaling=scaling))


def run(_context):
    print(r.run_fixture(NAME, build))
