"""A construction plane offset from the XY plane by a parameter, with a sketch and an extrude on it."""
import _support as s
from _support import adsk

NAME = "construction_plane"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "lift", "15")
    planes = root.constructionPlanes
    inp = planes.createInput()
    inp.setByOffset(root.xYConstructionPlane, s.expr("lift"))
    plane = planes.add(inp)
    sk = root.sketches.add(plane)
    s.corner_rectangle(sk, 0, 0, 2, 1, "w", "h", sk.originPoint)
    s.extrude(root, sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one", "d")


def run(_context):
    print(s.run_fixture(NAME, build))
