"""Converts one sketch in a fake session that refuses steps."""
from convert_support import fake, run
from fusion2solidcraft.session import StepFailed
from scbundles import rect_sketch, timeline_item

PLANE = rect_sketch(0)["plane"]


def refusing(message, refuses):
    """A session that refuses each step for which refuses(step) is true."""
    session = fake()
    plain = session.batch

    def batch(steps):
        for i, step in enumerate(steps):
            if refuses(step):
                session.log.append(("refused", step))
                raise StepFailed(i, message)
        return plain(steps)

    session.batch = batch
    return session


def convert(make_bundle, record, session):
    """The loss messages of the sketch, and the steps of the last batch that built it."""
    whole = {**record, "name": "Sketch1", "index": 0, "plane": PLANE}
    report, _ = run(make_bundle([timeline_item(0, "Sketch1", "Sketch")], sketches={0: whole}), session)
    builds = [c[1] for c in session.calls("batch") if c[1][0]["command"] == "sketch.create"]
    return [loss.message for loss in report.items[0]["losses"]], builds[-1] if builds else []


def named(steps, command):
    return [s["params"] for s in steps if s["command"] == command]
