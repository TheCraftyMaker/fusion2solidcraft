"""Cosmetic external threads: full length and a length from each end, left hand, metric, fine pitch, inch and BSP, a pin
along Y and one feature on two faces."""
import _runner as r
import _support as s
from _threads import Spec, pin, thread

NAME = "thread"


def build(design):
    s.user_parameter(design, "len", "8")
    thread(design, [pin(design, 0.0)])
    thread(design, [pin(design, 2.0)], Spec(right=False, length="len", offset="2 mm", high=False))
    thread(design, [pin(design, 4.0)], Spec(length="6 mm"))
    thread(design, [pin(design, 6.0, 6.35)], Spec("ANSI Unified Screw Threads", "1/4-20 UNC", "2A"))
    thread(design, [pin(design, 8.0)], Spec(designation="M6x0.75"))
    thread(design, [pin(design, 11.0, 20.955)], Spec("BSP Pipe Threads", "G 1/2-14", "A"))
    across = pin(design, 14.0, plane=design.rootComponent.xZConstructionPlane)
    thread(design, [across], Spec(length="6 mm", offset="1 mm"))
    thread(design, [pin(design, 16.0), pin(design, 18.0)])


def run(_context):
    print(r.run_fixture(NAME, build))
