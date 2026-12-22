"""Records of the chamfer feature and the context that its mapper gets."""

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from face_ops_support import BODY_TOKEN, CORNERS, edge, expr, feature
from mapper_support import feature_context
from scbundles import timeline_item
from scfakes import FakeSession
from scshapes import Box, box_topology

EQUAL = "EqualDistanceChamferEdgeSet"
TWO = "TwoDistancesChamferEdgeSet"
ANGLE = "DistanceAndAngleChamferEdgeSet"


def edge_set(kind=EQUAL, **fields):
    """One recorded edge set. A length or angle is given as (expression, value in cm, or radians for an angle)."""
    record = {"type": kind, "distance": ("1 mm", 0.1), "distance_two": None, "angle": None, "is_flipped": None,
              "is_tangent_chain": False}
    record.update(fields)
    return {key: expr(*value) if isinstance(value, tuple) else value for key, value in record.items()}


def two(flipped=False, chain=False):
    return edge_set(TWO, distance_two=("3 mm", 0.3), is_flipped=flipped, is_tangent_chain=chain)


def angled(flipped=False, chain=False):
    return edge_set(ANGLE, distance=("2 mm", 0.2), angle=("30 deg", 0.5236), is_flipped=flipped, is_tangent_chain=chain)


def chamfer_feature(sets=None, picks=None, corner="Chamfer", **props):
    sets = sets if sets is not None else [edge_set()]
    if picks is None:
        picks = [edge(p, role="edges.0") for p in CORNERS[:2]]
    base = {"corner_type": corner, "edge_sets": sets}
    base.update(props)
    return feature("Chamfer", base, picks)


FUSION_BODY = {"token": BODY_TOKEN, "name": "Body1", "component": "root", "faces": 7, "edges": 15, "volume_cm3": 1.98,
               "area_cm2": 9.0, "bbox_cm": [0, 0, 0, 2, 1, 1]}


def probe_context(make_bundle, record, fusion_shape):
    """A context whose Fusion result has the shape `fusion_shape`: one letter for each chamfer step, "F" for a step with
    flip and "P" for a step without. The fake chamfer writes the letters of the steps that it runs into the body."""
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                        timeline_item(2, record["name"], record["type"])], features={2: record},
                       results={2: [FUSION_BODY]}, steps={2: b"FUSION"})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession(bodies={"Body1": {"shape": ""}})
    session.topo["Body1"] = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    session.step_bodies[b"FUSION"] = [{"shape": fusion_shape}]

    def chamfer(fake, params):
        fake.bodies[params["body"]]["shape"] += "F" if params.get("flip") else "P"

    session.effects["solid.chamfer"] = chamfer
    return feature_context(load_bundle(path), 2, bodies=bodies, session=session)
