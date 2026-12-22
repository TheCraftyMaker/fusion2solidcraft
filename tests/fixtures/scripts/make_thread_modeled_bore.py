"""A modeled internal thread. A modeled thread is on its own, because its faces make a large bundle."""
import _runner as r
import _support as s
from _threads import Spec, bore, thread

NAME = "thread_modeled_bore"


def build(design):
    s.user_parameter(design, "deep", "3")
    thread(design, [bore(design, 0, "deep")], Spec(clazz="6H", internal=True, modeled=True))


def run(_context):
    print(r.run_fixture(NAME, build))
