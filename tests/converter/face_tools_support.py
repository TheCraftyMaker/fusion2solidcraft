"""Records of the draft, scale, split face and replace face features and the context that their mappers get."""

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from mapper_support import feature_context
from scbundles import timeline_item
from scfakes import FakeSession
from scshapes import Box, box_topology

BODY_TOKEN = "t1"
INDEX = 2
FUSION = b"FUSION"
FUSION_BODY = {"token": BODY_TOKEN, "name": "Body1", "component": "root", "faces": 6, "edges": 12, "volume_cm3": 2.0,
               "area_cm2": 10.0, "bbox_cm": [0, 0, 0, 2, 1, 1]}


def feature(type_, props, picks):
    return {"index": INDEX, "name": type_ + "1", "type": type_, "properties": props, "picks": picks}


def face_pick(role):
    """The +x face of the 20 x 10 x 10 mm box, as the add-in records it."""
    return {"kind": "face", "token": "f", "body_token": BODY_TOKEN, "point_cm": [2.0, 0.5, 0.5], "surface": "Plane",
            "area_cm2": 1.0, "role": role}


def plane_pick(role, origin_cm=(0, 0, 0), normal=(0, 0, 1)):
    return {"kind": "plane", "role": role, "name": "XY", "token": "p", "origin_cm": list(origin_cm),
            "normal": list(normal)}


def body_pick(role):
    return {"kind": "body", "role": role, "token": BODY_TOKEN, "name": "Body1", "component": "root"}


def draft_record(picks=None, **over):
    props = {"draft_type": "FixedPlane", "angle_mode": "Relative", "parting_line_type": None,
             "is_direction_flipped": False, "is_tangent_chain": False,
             "extent": {"type": "AngleExtentDefinition", "is_symmetric": False,
                        "angle": {"expression": "5", "value": 0.0872664626, "role": "Angle"}}}
    props.update(over)
    return feature("Draft", props, picks or [face_pick("faces"), plane_pick("plane")])


def scale_record(picks=None, **over):
    props = {"is_uniform": True, "origin_cm": [1.0, 0.0, 0.0],
             "factor": {"expression": "2", "value": 2.0, "role": "ScaleFactor"}, "factors": None}
    props.update(over)
    return feature("Scale", props, picks or [body_pick("bodies")])


def split_record(tools, split_type="SurfaceIntersection", extra=()):
    props = {"split_type": split_type, "is_splitting_tool_extended": True}
    return feature("SplitFace", props, [face_pick("faces")] + list(tools) + list(extra))


def replace_record(origin_cm=(0, 0, 1.5), picks=None):
    return feature("ReplaceFace", {"is_tangent_chain": False},
                   picks or [plane_pick("target", origin_cm=origin_cm)])


def faces_of(areas, normals=None, centroids=None):
    """A topology of planar faces with these areas. `normals` gives (normal, point) of each face instead."""
    if normals is not None:
        return {"faces": [{"index": i, "name": "F%d" % i, "surface_type": "plane", "area": 1.0, "plane_normal": list(n),
                           "point": list(p)} for i, (n, p) in enumerate(normals)], "edges": []}
    centroids = centroids or [[0, 0, 0]] * len(areas)
    return {"faces": [{"index": i, "name": "F%d" % i, "surface_type": "plane", "area": a, "plane_normal": [0, 0, 1],
                       "point": [0, 0, 0], "centroid": c} for i, (a, c) in enumerate(zip(areas, centroids))], "edges": []}


def context(make_bundle, record, shape="", fusion=None):
    """A context with a 20 x 10 x 10 mm box named Body1. The Fusion result has the shape `fusion`."""
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                        timeline_item(INDEX, record["name"], record["type"])], features={INDEX: record},
                       results={INDEX: [FUSION_BODY]}, steps={INDEX: FUSION}, sketches={0: _sketch()})
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession(bodies={"Body1": {"shape": shape}})
    session.topo["Body1"] = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    session.step_bodies[FUSION] = [{"shape": fusion}]
    return feature_context(load_bundle(path), INDEX, bodies=bodies, session=session)


def _sketch():
    lines = [{"id": "l%d" % i, "type": "SketchLine", "construction": False, "reference": False,
              "geometry": {"start": [0, 0, 0], "end": [1, 0, 0]}, "projected_from": None} for i in range(3)]
    identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    return {"index": 0, "name": "Sketch1", "plane": {"type": "ConstructionPlane", "name": "XY"}, "transform": identity,
            "curves": lines, "points": [], "constraints": [], "dimensions": []}
