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


def text_box_sketch(index=0, angle=0.0):
    """A sketch with the text "AB" (height 0.4 cm) and its construction text box, a point on the middle of the box's left side."""
    box = [(1.0, -1.0), (2.0, -1.0), (2.0, -1.5), (1.0, -1.5)]
    lines = []
    for n in range(4):
        (x0, y0), (x1, y1) = box[n], box[(n + 1) % 4]
        lines.append({"id": "c%d" % n, "type": "SketchLine", "construction": True, "reference": False,
                      "geometry": {"start": [x0, y0, 0.0], "end": [x1, y1, 0.0]}, "projected_from": None})
    text = {"id": "c4", "type": "SketchText", "construction": False, "reference": False, "projected_from": None,
            "geometry": {"text": "AB", "height": 0.4, "angle": angle, "font": "Arial Black"}}
    sketch = rect_sketch(index)
    sketch.update(curves=lines + [text], points=[{"id": "p0", "geometry": [1.0, -1.25, 0.0]}])
    return sketch


def text_pick(curve="c4", sketch=0):
    return {"kind": "sketch_curve", "sketch_index": sketch, "curve_id": curve, "point": [1.3, 0.0, 1.2], "role": "profile"}
