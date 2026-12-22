"""Cosmetic internal threads: a through bore, and blind bores with a length from each end."""
import _runner as r
import _support as s
from _threads import Spec, bore, thread

NAME = "thread_internal"


def build(design):
    s.user_parameter(design, "deep", "8")
    inside = Spec(clazz="6H", internal=True)
    thread(design, [bore(design, 0, "10 mm")], inside)
    thread(design, [bore(design, 1, "deep")], inside._replace(length="5 mm", offset="1 mm"))
    thread(design, [bore(design, 2, "deep")], inside._replace(length="5 mm", high=False))


def run(_context):
    print(r.run_fixture(NAME, build))
