"""Extrude with each operation (new body, join, cut, intersect) and each distance extent (one side, symmetric, two sides)."""
import _support as s
from _support import adsk

NAME = "extrude"


def build(design):
    root = design.rootComponent
    s.user_parameter(design, "w", "20")
    s.user_parameter(design, "h", "10")
    s.user_parameter(design, "depth", "5")
    xy = root.xYConstructionPlane
    ops = adsk.fusion.FeatureOperations

    sk = root.sketches.add(xy)
    s.corner_rectangle(sk, 0, 0, 2, 1, "w", "h", sk.originPoint)
    body1 = s.extrude(root, sk.profiles.item(0), ops.NewBodyFeatureOperation, "one", "depth").bodies.item(0)

    sk = root.sketches.add(xy)
    s.circle(sk, 5, 0, 0.5, "10 mm")
    body2 = s.extrude(root, sk.profiles.item(0), ops.NewBodyFeatureOperation, "symmetric", "h").bodies.item(0)

    sk = root.sketches.add(xy)
    s.circle(sk, 8, 0, 0.5, "10 mm")
    s.extrude(root, sk.profiles.item(0), ops.NewBodyFeatureOperation, "two", "depth", second="3 mm")

    sk = root.sketches.add(xy)
    s.corner_rectangle(sk, 1.5, 0.2, 1, 0.6, "10 mm", "6 mm")
    s.extrude(root, sk.profiles.item(0), ops.JoinFeatureOperation, "one", "3 mm")

    sk = root.sketches.add(xy)
    s.circle(sk, 0.5, 0.5, 0.2, "4 mm")
    s.extrude(root, sk.profiles.item(0), ops.CutFeatureOperation, "one", "3 mm", bodies=[body1])

    sk = root.sketches.add(xy)
    s.corner_rectangle(sk, 4.8, -1, 1.2, 2, "12 mm", "20 mm")
    s.extrude(root, sk.profiles.item(0), ops.IntersectFeatureOperation, "one", "depth", bodies=[body2])


def run(_context):
    print(s.run_fixture(NAME, build))
