"""Records of the face operations and the context that their mappers get."""

from pathlib import Path

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from mapper_support import feature_context
from scfakes import FakeSession
from scshapes import Box, box_topology
from scbundles import model_param, timeline_item, user_param


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"


TYPES = ("OffsetFaces", "DeleteFace", "Fillet", "Shell")


BODY_TOKEN = "t1"


INDEX = 2


def expr(text, value):
    return {"expression": text, "value": value}


def face(point_cm, area_cm2, surface="Plane", role="faces"):
    return {"kind": "face", "token": "f", "body_token": BODY_TOKEN, "point_cm": list(point_cm), "surface": surface,
            "area_cm2": area_cm2, "role": role}


def edge(point_cm, length_cm=1.0, role="edges.0", curve="Line3D"):
    return {"kind": "edge", "token": "e", "body_token": BODY_TOKEN, "point_cm": list(point_cm), "curve": curve,
            "length_cm": length_cm, "role": role}


TOP = face([1.0, 0.5, 1.0], 2.0)


# The vertical edges of a 20 x 10 x 10 mm box, as the add-in records them: the middle of the edge, in cm.
CORNERS = [[0.0, 1.0, 0.5], [2.0, 1.0, 0.5], [2.0, 0.0, 0.5], [0.0, 0.0, 0.5]]


def feature(type_, props, picks):
    return {"index": INDEX, "name": type_ + "1", "type": type_, "properties": props, "picks": picks}


def offset_feature(distance=expr("press", 0.3), picks=(TOP,)):
    return feature("OffsetFaces", {"distance": distance}, [dict(p, role="faces") for p in picks])


def fillet_feature(sets=None, picks=None, **props):
    sets = sets if sets is not None else [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("fillet_r", 0.2)}]
    if picks is None:
        picks = [edge(p) for p in CORNERS]
    base = {"fillet_feature_type": "Standard", "is_g2": False, "is_rolling_ball_corner": True, "is_tangent_chain": True,
            "edge_sets": sets}
    base.update(props)
    return feature("Fillet", base, picks)


def shell_feature(inside=expr("wall", 0.2), outside=None, picks=(TOP,), **props):
    base = {"shell_type": "Sharp", "inside_thickness": inside, "outside_thickness": outside, "is_tangent_chain": False}
    base.update(props)
    return feature("Shell", base, [dict(p, role="inputs") for p in picks])


def distance_param(role, expression, unit="mm", owner=INDEX):
    return model_param("d9", expression, 0.2, unit, (owner, role))


USER = [user_param("wall", "2 mm", 0.2, "mm")]


def context(make_bundle, record, params=(), topology=None):
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                        timeline_item(INDEX, record["name"], record["type"])], features={INDEX: record})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession()
    session.topo["Body1"] = topology or box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    return feature_context(load_bundle(path), INDEX, params, bodies=bodies, session=session)


def hole_topology():
    """A 20 x 10 x 10 mm box with a through hole of diameter 6 mm at (10, 5), whose wall is one cylinder face."""
    topo = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    topo["faces"].append({"index": 6, "name": "F6", "area": 188.4955592153876, "centroid": [10, 5, 5],
                          "point": [10, 8, 5], "surface_type": "cylinder",
                          "cylinder": {"origin": [10, 5, 0], "axis": [0, 0, 1], "radius": 3.0}})
    return topo


HOLE_WALL = face([1.0, 0.8, 0.5], 1.884955592153876, "Cylinder")
