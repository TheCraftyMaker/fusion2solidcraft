"""Tapped and clearance holes: metric and inch, full length and a shorter thread, right and left hand, cosmetic and
modeled, and a clearance hole. Each hole is on its own block."""
from typing import NamedTuple, Optional

import _runner as r
import _support as s
from _support import adsk, pt

NAME = "hole_tap"
METRIC = ("ISO Metric profile", "M6x1", "6H")
INCH = ("ANSI Unified Screw Threads", "1/4-20 UNC", "2B")


def block(design, n):
    return s.block(design, s.Rect(4.0 * n, 0.0, s.Size(2.0), s.Size(2.0)), "1 cm").bodies.item(0)


def place(design, n, hole):
    body = block(design, n)
    hole.setPositionByPoint(s.face_at(body, "z", "max"), pt(4.0 * n + 1.0, 1.0, 1.0))
    hole.participantBodies = [body]
    hole.setDistanceExtent(s.expr("8 mm"))


class Tap(NamedTuple):
    """One tapped hole: the thread as (type, designation, class), its hand, modeled or not, and a length or full."""

    thread: tuple = METRIC
    right: bool = True
    modeled: bool = False
    length: Optional[str] = None


def tapped(design, n, tap):
    """A tapped hole on block n."""
    info = adsk.fusion.ThreadInfo.create(False, True, tap.thread[0], tap.thread[1], tap.thread[2], tap.right)
    holes = design.rootComponent.features.holeFeatures
    hole = holes.createSimpleInput(s.expr("5 mm"))
    place(design, n, hole)
    hole.setToTappedHole(info)
    hole.isModeled = tap.modeled
    if tap.length:
        hole.setLengthAndOffset(s.expr(tap.length), s.expr("0 mm"))
    return holes.add(hole)


def clearance(design, n):
    """A clearance hole for an M6 screw, with the first ISO standard and fastener type that Fusion lists."""
    query = adsk.fusion.ClearanceHoleDataQuery.create()
    standard = [name for name in query.allStandards if "ISO" in name][0]
    fastener = [kind for kind in query.allFastenerTypes(standard) if "M6" in query.allSizes(standard, kind)][0]
    info = adsk.fusion.ClearanceHoleInfo.create(standard, fastener, "M6",
                                                adsk.fusion.ClearanceHoleFits.NormalClearanceHoleFit)
    print("clearance: %s / %s" % (standard, fastener))
    holes = design.rootComponent.features.holeFeatures
    hole = holes.createSimpleInput(s.expr("6 mm"))
    place(design, n, hole)
    hole.setToClearanceHole(info)
    return holes.add(hole)


def build(design):
    for n, tap in enumerate((Tap(), Tap(length="4 mm"), Tap(right=False), Tap(modeled=True), Tap(thread=INCH))):
        tapped(design, n, tap)
    clearance(design, 5)


def run(_context):
    print(r.run_fixture(NAME, build))
