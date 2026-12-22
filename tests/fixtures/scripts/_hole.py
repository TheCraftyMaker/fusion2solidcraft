"""What the hole fixtures share: one block for each hole, and the calls that place and add a hole."""
from typing import NamedTuple, Optional

import _support as s
from _support import adsk, pt

SIDE = 2.0
HEIGHT = 1.0
METRIC = ("ISO Metric profile", "M6x1", "6H")
INCH = ("ANSI Unified Screw Threads", "1/4-20 UNC", "2B")


def block(design, n):
    """A SIDE x SIDE x HEIGHT cm block in the n-th place along X. Returns its body."""
    return s.block(design, s.Rect(4.0 * n, 0.0, s.Size(SIDE), s.Size(SIDE)), "1 cm").bodies.item(0)


def holes(design):
    return design.rootComponent.features.holeFeatures


def top(body):
    return s.face_at(body, "z", "max")


def at_point(body, hole, x, y=1.0):
    """Puts `hole` at (x, y) cm on the top face of `body`."""
    hole.setPositionByPoint(top(body), pt(x, y, HEIGHT))
    hole.participantBodies = [body]


def simple(design, diameter="4 mm"):
    return holes(design).createSimpleInput(s.expr(diameter))


def add(design, hole, depth=None, tip=None):
    if depth:
        hole.setDistanceExtent(s.expr(depth))
    if tip:
        hole.tipAngle = s.expr(tip)
    return holes(design).add(hole)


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
    body = block(design, n)
    at_point(body, hole, 4.0 * n + 1.0)
    hole.setDistanceExtent(s.expr("deep"))
    hole.setToTappedHole(info)
    hole.isModeled = tap.modeled
    # A new tapped hole has a thread length of its own, which can be longer than the hole.
    if tap.length:
        hole.setLengthAndOffset(s.expr(tap.length), s.expr("0 mm"))
    else:
        hole.isFullLength = True
    return holes.add(hole)
