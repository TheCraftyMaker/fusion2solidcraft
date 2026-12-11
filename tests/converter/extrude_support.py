"""Extrude features in a bundle, the context that the Extrude mapper gets, and its one step."""

import json
from pathlib import Path

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scfakes import FakeSession
from scbundles import model_param, rect_sketch, timeline_item, user_param


PARAMS = [
    user_param("detail_depth", "1 mm", 0.1, "mm"),
    model_param("d1", "detail_depth * 2", 0.2, "mm", (1, "AlongDistance")),
]


WHOLE = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]


def profile_session(profiles=WHOLE):
    """A FakeSession whose Sketch1 has the given regions."""
    session = FakeSession()
    session.profiles["Sketch1"] = profiles
    return session


def context(make_bundle, feature, result=None, sketch=None, **fields):
    """The context of an Extrude feature after Sketch1. `fields` are keywords of feature_context (bodies, params,
    session)."""
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, feature["name"], "Extrude")],
                       features={1: feature}, sketches={0: sketch or rect_sketch(0)},
                       results={1: result} if result is not None else None)
    fields.setdefault("session", profile_session())
    return feature_context(load_bundle(path), 1, sketches={0: "Sketch1"}, **fields)


def mapped(ctx):
    steps = MAPPERS["Extrude"](ctx)
    assert [s["command"] for s in steps] == ["solid.extrude"]
    return steps[0]["params"]


def participant(token, name, component="Body"):
    return {"kind": "body", "role": "participant", "token": token, "name": name, "component": component}


TASK8 = json.loads((Path(__file__).parent / "data" / "task8_extrude.json").read_text(encoding="utf-8"))


def task8_bundle(make_bundle):
    t = TASK8
    steps = {i: (Path(__file__).parent / "data" / ("task8_extrude_%d.step" % i)).read_bytes() for i in (3, 11)}
    return make_bundle(t["timeline"], features={int(i): f for i, f in t["features"].items()},
                       sketches={int(i): s for i, s in t["sketches"].items()},
                       results={int(i): r for i, r in t["results"].items()}, steps=steps,
                       parameters=t["parameters"])


PLATE_BOX = [20, 10, 5, [0, 0, 0]]
BOSS_BOX = [5, 5, 3, [5, 2.5, 5]]
