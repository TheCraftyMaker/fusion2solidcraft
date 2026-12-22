"""Hole features in a bundle and the context that the Hole mapper gets. The body is a 20 x 10 x 10 mm box."""

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scbundles import rect_sketch, timeline_item
from scfakes import FakeSession
from scshapes import Box, box_topology

BODY_TOKEN = "t1"
BOX = Box(0, 0, 0, 20, 10, 10)
CURVE_POINTS = "c0"
SC_CURVE_POINTS = "f_c0"


def expr(text, value=0.0):
    return {"expression": text, "value": value}


def extent(kind="DistanceExtentDefinition", distance=None, offset=None):
    if kind == "DistanceExtentDefinition" and distance is None:
        distance = expr("5 mm", 0.5)
    return {"type": kind, "distance": distance, "offset": offset}


def thread(**over):
    record = {"designation": "M6x1", "class": "6H", "is_right_handed": True, "is_modeled": False, "is_full_length": True,
              "length": None, "offset": None, "is_tapered": False, "minor_diameter_cm": 0.4917}
    record.update(over)
    return record


def placement(kind="PointHolePositionDefinition", **extra):
    return {"type": kind, **extra}


def participant():
    return {"kind": "body", "token": BODY_TOKEN, "name": "Body1", "role": "participant"}


def hole(picks=None, **over):
    """A Hole record as the add-in writes it (schema/features/hole.schema.json): a 4 mm hole, 5 mm deep, on the top face."""
    props = {
        "hole_type": "Simple", "tap_type": "Simple", "diameter": expr("4 mm", 0.4), "tip_angle": expr("118 deg", 2.06),
        "cb_diameter": None, "cb_depth": None, "cs_diameter": None, "cs_angle": None, "extent": extent(),
        "position": [0.5, 0.5, 1.0], "direction": [0.0, 0.0, -1.0], "is_default_direction": True,
        "placement": placement(), "sketch_points": [], "clearance": None, "thread": None,
    }
    props.update(over)
    return {"index": 1, "name": "Hole1", "type": "Hole", "properties": props,
            "picks": [participant()] if picks is None else list(picks)}


def top_sketch():
    """A sketch on the top face of the box (z = 1 cm), with a standalone point p0 and a circle c0."""
    sketch = rect_sketch(0)
    sketch["transform"] = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1.0, 0, 0, 0, 1]
    sketch["curves"] = [{"id": CURVE_POINTS, "type": "SketchCircle", "construction": False, "reference": False,
                         "geometry": {"center": [1.5, 0.5, 0.0], "normal": [0.0, 0.0, 1.0], "radius": 0.1}, "projected_from": None},
                        {"id": "c1", "type": "SketchLine", "construction": False, "reference": False,
                         "geometry": {"start": [0.2, 0.2, 0.0], "end": [0.4, 0.2, 0.0]}, "projected_from": None}]
    sketch["points"] = [{"id": "p0", "geometry": [0.5, 0.5, 0.0]}]
    return sketch


def point_at(x, y, z=1.0, sketch=0):
    return {"sketch_index": sketch, "point_cm": [x, y, z]}


def context(make_bundle, feature, sketch=None, **fields):
    """The context of a Hole feature after Sketch1, with the box as Body1."""
    items = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, feature["name"], "Hole")]
    path = make_bundle(items, features={1: feature}, sketches={0: sketch or top_sketch()})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession()
    session.topo["Body1"] = box_topology("Body1", BOX)
    fields.setdefault("sketch_refs", {0: (7, {CURVE_POINTS: SC_CURVE_POINTS, "c1": "f_c1"})})
    return feature_context(load_bundle(path), 1, bodies=bodies, session=session, sketches={0: "Sketch1"}, **fields)


def mapped(ctx):
    steps = MAPPERS["Hole"](ctx)
    assert [s["command"] for s in steps] == ["solid.hole"] * len(steps)
    return [s["params"] for s in steps]
