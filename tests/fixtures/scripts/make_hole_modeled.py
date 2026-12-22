"""A tapped hole with a modeled thread. It is on its own, because the faces of a thread make a large bundle."""
import _runner as r
import _support as s
from _hole import Tap, tapped

NAME = "hole_modeled"


def build(design):
    s.user_parameter(design, "deep", "3")
    tapped(design, 0, Tap(modeled=True))


def run(_context):
    print(r.run_fixture(NAME, build))
