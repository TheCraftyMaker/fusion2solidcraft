"""Delete Face of the wall of a hole, which heals the hole."""
import _runner as r
import _support as s
from _support import adsk

NAME = "delete_face"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "bore", "6")
    body = s.block(design, anchor=True).bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    s.circle(sk, 1.0, 0.5, 0.3, "bore")
    s.extrude(root, sk.profiles.item(0), adsk.fusion.FeatureOperations.CutFeatureOperation, "one", "20 mm", bodies=[body])
    wall = [f for f in body.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]
    root.features.deleteFaceFeatures.add(wall)


def run(_context):
    print(r.run_fixture(NAME, build))
