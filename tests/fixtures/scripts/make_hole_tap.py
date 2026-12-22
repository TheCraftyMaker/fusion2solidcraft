"""Tapped and clearance holes: metric and inch, full length and a shorter thread, right and left hand, and a clearance
hole. Each hole is on its own block."""
import _runner as r
import _support as s
from _hole import INCH, Tap, at_point, block, tapped
from _support import adsk

NAME = "hole_tap"


def clearance(design, n):
    """A clearance hole for an M6 screw, with the first ISO standard and fastener type that Fusion lists."""
    query = adsk.fusion.ClearanceHoleDataQuery.create()
    standard = [name for name in query.allStandards if "ISO" in name][0]
    fastener = [kind for kind in query.allFastenerTypes(standard) if "M6" in query.allSizes(standard, kind)][0]
    info = adsk.fusion.ClearanceHoleInfo.create(standard, fastener, "M6",
                                                adsk.fusion.ClearanceHoleFits.NormalClearanceHoleFit)
    print("clearance: %s / %s" % (standard, fastener))
    holes = design.rootComponent.features.holeFeatures
    hole = holes.createSimpleInput(s.expr("6.6 mm"))
    body = block(design, n)
    at_point(body, hole, 4.0 * n + 1.0)
    hole.setDistanceExtent(s.expr("deep"))
    hole.setToClearanceHole(info)
    return holes.add(hole)


def build(design):
    s.user_parameter(design, "deep", "8")
    for n, tap in enumerate((Tap(), Tap(length="4 mm"), Tap(right=False), Tap(thread=INCH))):
        tapped(design, n, tap)
    clearance(design, 4)


def run(_context):
    print(r.run_fixture(NAME, build))
