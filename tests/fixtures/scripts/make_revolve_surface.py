"""Surface revolve of a closed profile: one side, 270 degrees, about a sketch line."""
import _runner as r
import _support as s
from _support import adsk
from make_revolve import profile_sketch, revolve

NAME = "revolve_surface"


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "sweep", "270", "deg")
    sk, line = profile_sketch(root, root.xYConstructionPlane, 2, axis=((0, -1), (0, 4)))
    revolve(root, sk, line, adsk.fusion.FeatureOperations.NewBodyFeatureOperation, ("one", "sweep"), solid=False)


def run(_context):
    print(r.run_fixture(NAME, build))
