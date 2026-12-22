"""Records of fillet edge sets and a context whose Fusion result has a chosen shape."""

from face_ops_support import BODY_TOKEN, CORNERS, USER, edge, expr, fillet_feature
from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from mapper_support import feature_context, steps_of
from scbundles import timeline_item
from scfakes import FakeSession
from scshapes import Box, box_topology


CHORD = {"type": "ChordLengthFilletEdgeSet", "radius": None, "chord_length": expr("chord_w", 0.3)}
VARIABLE = {"type": "VariableRadiusFilletEdgeSet", "radius": None, "start_radius": expr("1 mm", 0.1),
            "end_radius": expr("3 mm", 0.3), "mid_points": [{"position": expr("0.25", 0.25), "radius": expr("2 mm", 0.2)}],
            "start_point_cm": [0.0, 0.0, 1.0]}
ASYMMETRIC = {"type": "AsymmetricFilletEdgeSet", "radius": None, "offset_one": expr("1 mm", 0.1),
              "offset_two": expr("3 mm", 0.3), "is_flipped": True}
ONE_EDGE = [edge(CORNERS[0])]


FUSION_BODY = {"token": BODY_TOKEN, "name": "Body1", "component": "root", "faces": 7, "edges": 15, "volume_cm3": 1.98,
               "area_cm2": 9.0, "bbox_cm": [0, 0, 0, 2, 1, 1]}


def probe_context(make_bundle, record, fusion_shape, params=()):
    """A context whose Fusion result has the shape `fusion_shape`. The fake fillet writes the orientation of the step it
    runs into the body: "F" or "P" for a two-distance fillet with or without flip, and "radius>radius2" otherwise."""
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                        timeline_item(2, record["name"], record["type"])], features={2: record},
                       results={2: [FUSION_BODY]}, steps={2: b"FUSION"})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession(bodies={"Body1": {"shape": ""}})
    session.topo["Body1"] = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    session.step_bodies[b"FUSION"] = [{"shape": fusion_shape}]

    def fillet(fake, step):
        if step["type"] == "two_distance":
            shape = "F" if step["flip"] else "P"
        else:
            shape = f"{step['radius']}>{step.get('radius2')}"
        fake.bodies[step["body"]]["shape"] = shape

    session.effects["solid.fillet"] = fillet
    return feature_context(load_bundle(path), 2, list(params) + USER, bodies=bodies, session=session)


def one_step(make_bundle, record_set, params=(), fusion_shape=None, **props):
    record = fillet_feature([record_set], ONE_EDGE, **props)
    if fusion_shape is None:
        fusion_shape = "F" if record_set.get("is_flipped") else "1 mm>3 mm"
    ctx = probe_context(make_bundle, record, fusion_shape, params)
    return steps_of(ctx, "Fillet", ["solid.fillet"])[0]
