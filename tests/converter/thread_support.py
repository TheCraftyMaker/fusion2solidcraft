"""Records of the Thread feature, and a fake SolidCraft that answers solid.thread as SolidCraft 0.68.0 does.

The body is a 6 mm pin along Z, 20 mm long."""
import math

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.session import StepFailed
from mapper_support import feature_context
from scbundles import timeline_item
from scfakes import FakeSession

BODY_TOKEN = "t1"
RADIUS, HEIGHT = 3.0, 20.0
# The user parameters that the fake knows, in mm.
PARAMETERS = {"len": 8.0}


def expr(text, value):
    return {"expression": text, "value": value}


def thread_record(**over):
    record = {"designation": "M6x1", "class": "6g", "is_right_handed": True, "is_modeled": False, "is_full_length": True,
              "is_internal": False, "length": None, "offset": None, "pitch_cm": 0.1, "major_diameter_cm": 0.6,
              "minor_diameter_cm": 0.5035}
    record.update(over)
    return record


def limited(length=8.0, offset=0.0, **over):
    """The thread record of a thread with a length, in mm."""
    return thread_record(is_full_length=False, length=expr("%g mm" % length, length / 10),
                         offset=expr("%g mm" % offset, offset / 10), **over)


def face(x_cm=0.0):
    """The record of one threaded face: the pin whose axis is at x_cm."""
    return {"low_cm": [x_cm, 0.0, 0.0], "high_cm": [x_cm, 0.0, HEIGHT / 10]}


def face_pick(x_cm=0.0, token=BODY_TOKEN):
    return {"kind": "face", "token": "f", "body_token": token, "point_cm": [x_cm + RADIUS / 10, 0.0, 1.0],
            "surface": "Cylinder", "area_cm2": 2 * math.pi * RADIUS * HEIGHT / 100, "role": "face"}


def feature(thread=None, faces=None, location=None, picks=None, **props):
    faces = [face()] if faces is None else faces
    if picks is None:
        picks = [face_pick(f["low_cm"][0]) for f in faces]
    record = {"thread": thread_record() if thread is None else thread, "location": location, "faces": faces}
    record.update(props)
    return {"index": 1, "name": "Thread1", "type": "Thread", "properties": record, "picks": picks}


def cylinder_face(x_mm, n):
    return {"index": n, "name": "side%d" % n, "surface_type": "cylinder",
            "area": 2 * math.pi * RADIUS * HEIGHT,
            "cylinder": {"origin": [x_mm, 0, 0], "axis": [0, 0, 1], "radius": RADIUS}}


def cone_face(apex_z, half_angle_deg=59.0, x_mm=0.0):
    return {"index": 9, "name": "tip", "surface_type": "cone", "area": 1.0,
            "cone": {"apex": [x_mm, 0, apex_z], "axis": [0, 0, 1], "half_angle_deg": half_angle_deg}}


class Reply:
    """What the fake SolidCraft says about each thread. `change` overwrites fields of every thread in the replies."""

    def __init__(self):
        self.change = {}

    def __call__(self, fake, params):
        threads = []
        for one in params["faces"]:
            x = round(one["point"][0] - RADIUS, 6)
            start, end = 0.0, HEIGHT
            if "from" in params:
                offset = float(params.get("offset", "0 mm").split()[0])
                length = PARAMETERS.get(params["length"]) or float(params["length"].split()[0])
                if params["from"][2] < HEIGHT / 2:
                    start, end = offset, min(HEIGHT, offset + length)
                else:
                    start, end = max(0.0, HEIGHT - offset - length), HEIGHT - offset
            thread = {"axis": [0, 0, 1], "axis_point": [x, 0, 0], "body": one["body"], "start": start, "end": end,
                      "hand": params.get("hand", "right"), "internal": False, "pitch": 1.0, "major_diameter": 6.0}
            thread.update(self.change)
            threads.append(thread)
        return {"feature": 7, "thread": threads[0], "threads": threads}


def context(make_bundle, record, **fields):
    path = make_bundle([timeline_item(0, "Extrude1", "Extrude"), timeline_item(1, record["name"], "Thread")],
                       features={1: record})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession(bodies={"Body1": {}})
    xs = [f["low_cm"][0] * 10 for f in record["properties"]["faces"]]
    session.topo["Body1"] = {"body": "Body1", "faces": [cylinder_face(x, n) for n, x in enumerate(xs)], "edges": []}
    session.effects["solid.thread"] = Reply()
    return feature_context(load_bundle(path), 1, bodies=bodies, session=session, **fields)


def refuse_steps(ctx):
    def refuse(_params):
        return StepFailed(0, "an M8x1.25 thread does not fit a 6.00 mm shaft")

    ctx.session.fail["solid.thread"] = refuse


def mapped(ctx):
    """The params of the solid.thread steps. Fails when the mapper adds another command."""
    steps = MAPPERS["Thread"](ctx)
    assert [s["command"] for s in steps] == ["solid.thread"] * len(steps)
    return [s["params"] for s in steps]


def steps_of(ctx):
    return MAPPERS["Thread"](ctx)
