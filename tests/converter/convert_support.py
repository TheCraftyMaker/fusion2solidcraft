"""A one-plate bundle, a fake session that grows it, and a conversion run, for the convert tests."""

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.convert import convert
from fusion2solidcraft.report import (
    Report,
)
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm
from scbundles import Extent, extrude_feature, rect_sketch, timeline_item


PLATE = Box(0, 0, 0, 20, 10, 5)


TALLER = Box(0, 0, 0, 20, 10, 8)


def plate_bundle(make_bundle, second=None, **kwargs):
    """Sketch 0, then Extrude 1 (new body, 5 mm). `second` adds Extrude 2 (join, to 8 mm)."""
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    features = {1: extrude_feature(1, "Extrude1")}
    results = {1: [box_cm("t1", "Body1", PLATE)]}
    steps = {1: b"STEP-1"}
    if second:
        timeline.append(timeline_item(2, "Extrude2", second))
        features[2] = extrude_feature(2, "Extrude2", "Join", extent=Extent(one=("3 mm", 0.3)))
        features[2]["type"] = second
        results[2] = [box_cm("t1", "Body1", TALLER)]
        steps[2] = b"STEP-2"
    return make_bundle(timeline, features=features, sketches={0: rect_sketch(0)}, results=results, steps=steps, **kwargs)


def second_extrude_bundle(make_bundle, second, recorded=(1, 2)):
    """Sketch 0 and Extrude 1 as in plate_bundle, then the Extrude record `second` as item 2, whose result is 8 mm tall.
    `recorded` lists the items that have a results/<index>.step."""
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, second["name"], "Extrude")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1"), 2: second}, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", PLATE)], 2: [box_cm("t1", "Body1", TALLER)]},
                       steps={i: b"STEP-%d" % i for i in recorded})


def grow(session, params):
    """solid.extrude in the fake: a new 5 mm plate, or a join that makes it 8 mm tall."""
    if params["operation"] == "new":
        session.bodies[params["body_name"]] = box_mm(PLATE)
        return {"created_bodies": [params["body_name"]], "changed_bodies": []}
    name = "Body1"
    session.bodies[name] = box_mm(TALLER)
    return {"created_bodies": [], "changed_bodies": [name]}


def fake():
    session = FakeSession()
    session.effects["solid.extrude"] = grow
    session.step_bodies = {b"STEP-1": [box_mm(PLATE)], b"STEP-2": [box_mm(TALLER)], b"STEP-ALL": [box_mm(TALLER)]}
    return session


def run(path, session):
    report = Report()
    lines = []
    convert(load_bundle(path), session, report, lambda index, total, label: lines.append((index, total, label)))
    return report, lines


def _failing(session, method, error, when=lambda *args: True):
    original = getattr(session, method)

    def wrapper(*args, **kwargs):
        if when(*args):
            raise error
        return original(*args, **kwargs)

    setattr(session, method, wrapper)


def sketch_names(session):
    return [step["params"]["name"] for _, steps in session.calls("batch") for step in steps if step["command"] == "sketch.create"]
