"""Rib and Web records, and the context that their mappers get: a body with walls at x = 0 and x = 40 mm and a sketch
between them."""

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from mapper_support import feature_context
from scbundles import timeline_item
from scfakes import FakeSession

INDEX, SKETCH = 2, 0
BODY_TOKEN = "t1"
FUSION = b"FUSION"
FUSION_BODY = {"token": BODY_TOKEN, "name": "Body1", "component": "root", "faces": 6, "edges": 12, "volume_cm3": 2.0,
               "area_cm2": 10.0, "bbox_cm": [0, 0, 0, 4, 1, 1]}
# The curves of the sketch in cm: a chain of c0 and c1, and c2 on its own.
LINES = {"c0": ((1.0, 1.0), (2.0, 1.0)), "c1": ((2.0, 1.0), (3.0, 1.0)), "c2": ((1.5, 2.0), (3.5, 2.0))}


def size(text, value, role):
    return {"expression": text, "value": value, "role": role}


def record(kind, curves=("c0", "c1"), **over):
    props = {"thickness": size("2 mm", 0.2, "Thickness"), "is_symmetric": True, "is_flipped": False,
             "is_thickness_from_top": False, "extent_type": "ToNext", "depth": None, "draft_angle": None,
             "fillet_radius": None}
    props.update({"is_extended": True} if kind == "Web" else {"is_draft_direction_flipped": False})
    props.update(over)
    picks = [{"kind": "sketch_curve", "role": "curve", "sketch_index": SKETCH, "curve_id": c, "point": [0, 0, 0]}
             for c in curves]
    return {"index": INDEX, "name": kind + "1", "type": kind, "properties": props, "picks": picks}


def _sketch():
    curves = [{"id": c, "type": "SketchLine", "construction": False, "reference": False, "projected_from": None,
               "geometry": {"start": [*a, 0], "end": [*b, 0]}} for c, (a, b) in LINES.items()]
    identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    return {"index": SKETCH, "name": "Sketch1", "plane": {"type": "ConstructionPlane", "name": "XY"},
            "transform": identity, "curves": curves, "points": [], "constraints": [], "dimensions": []}


def _to_walls(_body, points):
    return [max(0.0, min(p[0], 40.0 - p[0])) for p in points]


def context(make_bundle, feature, accepts=lambda steps: True, bodies=(FUSION_BODY,)):
    """The context of `feature`. The body gets the shape of Fusion's result when accepts(steps) is true for a batch."""
    path = make_bundle([timeline_item(SKETCH, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                        timeline_item(INDEX, feature["name"], feature["type"])], features={INDEX: feature},
                       results={INDEX: list(bodies)}, steps={INDEX: FUSION}, sketches={SKETCH: _sketch()})
    body_map = BodyMap()
    body_map.bind(BODY_TOKEN, "Body1")
    session = FakeSession(bodies={"Body1": {"shape": "before"}})
    session.step_bodies[FUSION] = [{"shape": "fusion"}]
    session.distances = _to_walls

    def build(fake, _params):
        steps = fake.calls("batch")[-1][1]
        fake.bodies["Body1"]["shape"] = "fusion" if accepts(steps) else "other"

    session.effects.update({"solid.rib": build, "solid.web": build})
    refs = {SKETCH: (7, {c: "s" + c for c in LINES})}
    return feature_context(load_bundle(path), INDEX, bodies=body_map, session=session, sketch_refs=refs)
