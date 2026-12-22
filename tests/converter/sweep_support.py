"""Sweep records in a bundle, the context that the Sweep mapper gets, and its one step."""
import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import NotMapped
from mapper_support import feature_context, steps_of
from scbundles import profile_pick, rect_sketch, timeline_item
from scfakes import FakeSession

REFS = {1: (17, {"c0": "s1", "c1": "s2"}), 2: (19, {"c0": "r1", "c1": "r2"})}
NAMES = {0: "Sketch1", 1: "Sketch2", 2: "Sketch3"}


def expr(text, value):
    return {"expression": text, "value": value}


def curve(sketch=1, curve_id="c0"):
    return {"kind": "sketch_curve", "sketch_index": sketch, "curve_id": curve_id, "point": [0, 0, 0], "opposed": False}


PLAIN = {"operation": "NewBody", "is_solid": True, "orientation": "Perpendicular", "twist_angle": expr("0 deg", 0.0),
         "taper_angle": expr("0 deg", 0.0), "distance_one": expr("1", 1.0), "distance_two": None, "path": [curve()],
         "path_closed": False, "guide_rail": None, "guide_surfaces": 0, "profile_scaling": "Scale",
         "direction_flipped": False, "taper_circle": None, "path_line": None}

LINE = {"start_cm": [0, 0, 0], "end_cm": [4, 0, 0]}
CIRCLE = {"center_cm": [0, 0, 0], "radius_cm": 0.5}


def sweep(picks=None, **over):
    return {"index": 3, "name": "Sweep1", "type": "Sweep", "properties": dict(PLAIN, **over),
            "picks": [profile_pick()] if picks is None else picks}


def context(make_bundle, feature, session=None, result=None, **fields):
    items = [timeline_item(i, NAMES[i], "Sketch") for i in range(3)] + [timeline_item(3, "Sweep1", "Sweep")]
    sketches = {i: rect_sketch(i, NAMES[i]) for i in range(3)}
    path = make_bundle(items, features={3: feature}, sketches=sketches, results={3: result} if result else None)
    session = session or FakeSession()
    session.profiles.setdefault("Sketch1", [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}])
    fields.setdefault("sketch_refs", REFS)
    return feature_context(load_bundle(path), 3, sketches=dict(NAMES), session=session, **fields)


def params(make_bundle, feature, **fields):
    return steps_of(context(make_bundle, feature, **fields), "Sweep", ["solid.sweep"])[0]


def refused(make_bundle, feature, **fields):
    with pytest.raises(NotMapped) as err:
        params(make_bundle, feature, **fields)
    return str(err.value)
