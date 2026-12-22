"""Sweep: perpendicular and parallel orientation, twist both ways along the path and taper."""
import _runner as r
import _support as s
import _sweeps as w

NAME = "sweep"
ITEMS = ("bend", "offset", "parallel", "twist", "twist_back", "twist_bend", "taper", "taper_back")


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "turn", "-25", "deg")
    band = {name: 4.0 * n for n, name in enumerate(ITEMS)}

    y = band["bend"]
    w.sweep(root, w.circle_profile(root, y), w.curves_path(w.bend(root, y)))
    y = band["offset"]
    w.sweep(root, w.square_profile(root, y, half=0.3, shift=0.5), w.curves_path(w.bend(root, y)))
    # A parallel profile must keep crossing its plane, so its path turns by less than 90 degrees.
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


def run(_context):
    print(r.run_fixture(NAME, build))
