"""Loft records in a bundle, the context that the Loft mapper gets, and a fake solid.loft."""

import pytest

from face_ops_support import BODY_TOKEN
from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scbundles import profile_pick, rect_sketch, timeline_item
from scfakes import FakeSession
from scshapes import Box, box_cm, box_topology

FREE = {"type": "LoftFreeEndCondition"}
RESULT = [box_cm("t9", "Body2", Box(0, 0, 0, 20, 10, 10))]


def number(value):
    return {"expression": "%g" % value, "value": value}


def direction(angle_rad=0.0, weight=1.0):
    return {"type": "LoftDirectionEndCondition", "angle": number(angle_rad), "weight": number(weight)}


def weighted(kind, weight=1.0):
    return {"type": kind, "weight": number(weight)}


def profile(n, sketch=None):
    """The profile pick of section `n`: the whole rectangle of the sketch at timeline index `sketch` (default n)."""
    return dict(profile_pick(n if sketch is None else sketch), role="section.%d" % n)


def face(n):
    return {"kind": "face", "role": "section.%d" % n, "body_token": BODY_TOKEN, "point_cm": [1.0, 0.5, 1.0],
            "surface": "Plane", "area_cm2": 2.0}


def point(n, sketch, at=(1.0, 0.5, 2.0)):
    return {"kind": "point", "role": "section.%d" % n, "sketch_index": sketch, "point_cm": list(at)}


def curve(role, sketch, curve_id):
    return {"kind": "sketch_curve", "role": role, "sketch_index": sketch, "curve_id": curve_id, "point": [0.0, 0.0, 0.0]}


def participant():
    return {"kind": "body", "role": "participant", "token": BODY_TOKEN, "name": "Body1", "component": "Body"}


def section(kind="Profile", condition=None):
    return {"entity": kind, "condition": condition}


def loft_feature(picks=None, sections=None, rails=(), operation="NewBody", **props):
    """A Loft record as the add-in writes it (schema/features/loft.schema.json): two profile sections with free ends
    unless `picks` or `sections` say otherwise."""
    sections = sections or [section(condition=FREE), section(condition=FREE)]
    body = {"operation": operation, "is_solid": True, "is_closed": False, "sections": sections, "rails": list(rails)}
    body.update(props)
    picks = [profile(0), profile(1)] if picks is None else picks
    return {"index": 3, "name": "Loft1", "type": "Loft", "properties": body, "picks": picks}


def fake_loft(shape_of):
    """A fake solid.loft that makes or changes a body whose shape is `shape_of(params)`."""
    def run(session, params):
        name = params.get("body_name") or (params.get("targets") or ["Body1"])[0]
        session.bodies[name] = {"shape": shape_of(params)}
        return {"created_bodies" if "body_name" in params else "changed_bodies": [name]}
    return run


def context(make_bundle, feature, fusion_shape="loft", shape_of=lambda params: "loft", result=RESULT, **fields):
    """The context of a Loft after the sketches at timeline indexes 0, 1 and 2, whose Fusion result has `fusion_shape`."""
    sketches = {i: rect_sketch(i, "Sketch%d" % (i + 1)) for i in (0, 1, 2)}
    items = [timeline_item(i, "Sketch%d" % (i + 1), "Sketch") for i in (0, 1, 2)]
    items.append(timeline_item(3, "Loft1", "Loft"))
    path = make_bundle(items, features={3: feature}, sketches=sketches,
                       results={3: result} if result else None, steps={3: b"FUSION"} if result else None)
    session = FakeSession(bodies={"Body1": {"shape": "before"}})
    session.topo["Body1"] = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    for i in (0, 1, 2):
        session.profiles["Sketch%d" % (i + 1)] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]
    session.step_bodies[b"FUSION"] = [{"shape": fusion_shape}]
    session.effects["solid.loft"] = fake_loft(shape_of)
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    names = {i: "Sketch%d" % (i + 1) for i in (0, 1, 2)}
    refs = {i: (7 + i, {"l0": "c10", "l1": "c11"}) for i in (0, 1, 2)}
    fields.setdefault("sketches", names)
    return feature_context(load_bundle(path), 3, session=session, bodies=bodies, sketch_refs=refs, **fields)


def mapped(ctx):
    steps = MAPPERS["Loft"](ctx)
    assert [s["command"] for s in steps] == ["solid.loft"]
    return steps[0]["params"]


def refused(make_bundle, feature, match, **kw):
    with pytest.raises(NotMapped, match=match):
        MAPPERS["Loft"](context(make_bundle, feature, **kw))
