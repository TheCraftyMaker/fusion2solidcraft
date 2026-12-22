"""Extrude features in a bundle, the context that the Extrude mapper gets, and its one step."""

import json
from pathlib import Path

import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scfakes import FakeSession
from scbundles import model_param, rect_sketch, timeline_item, user_param
from scshapes import Box, box_cm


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


# The default profile_pick() lies at (1.0, 0.5, 0.0) cm.
UP, DOWN = [0.0, 0.0, 1.0], [0.0, 0.0, -1.0]
BOX = [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))]


def bodies():
    """The body map with Body1, the target of the join, cut and intersect tests."""
    known = BodyMap()
    known.bind("t0", "Body1", "Body")
    return known


def to_extent(point, normal=None, offset=0.0, minimum=True):
    rec = {"type": "ToEntityExtentDefinition", "offset": {"expression": "%g mm" % (offset * 10), "value": offset},
           "is_chained": False, "is_minimum_solution": minimum, "entity_point_cm": point}
    if normal:
        rec["entity_normal"] = normal
    return rec


def pick(kind, role, **fields):
    return dict({"kind": kind, "role": role}, **fields)


def plane_pick(role="to", name="Stop"):
    return pick("plane", role, token="p", name=name)


def thin(location="Side1", thickness="1 mm", value=0.1, **extra):
    return dict({"is_thin_extrude": True, "thin_wall_location_one": location,
                 "thin_wall_thickness_one": {"expression": thickness, "value": value},
                 "thin_wall_thickness_two": None}, **extra)


def angle(degrees):
    return {"expression": "%g deg" % degrees, "value": degrees * 3.141592653589793 / 180}


def steps(make_bundle, feature, result=BOX, **fields):
    return MAPPERS["Extrude"](context(make_bundle, feature, result, **fields))


def refused(make_bundle, feature, result=BOX, **fields):
    with pytest.raises(NotMapped) as err:
        steps(make_bundle, feature, result, **fields)
    return err.value.reason


def from_start(normal, offset):
    return {"type": "FromEntityStartDefinition", "offset": {"expression": "%g mm" % (offset * 10), "value": offset},
            "entity_point_cm": [0, 0, 1.0], "entity_normal": normal}
