"""A modeled external thread. A modeled thread is on its own, because its faces make a large bundle."""
import _runner as r
import _support as s
from _threads import Spec, pin, thread

NAME = "thread_modeled"


def build(design):
    s.user_parameter(design, "tall", "3")
    thread(design, [pin(design, 0.0, height="tall")], Spec(modeled=True))


def run(_context):
    print(r.run_fixture(NAME, build))
