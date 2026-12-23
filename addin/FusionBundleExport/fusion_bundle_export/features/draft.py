"""Draft: the draft type, the angle extent, the direction and tangent-chain flags, and the picks of the faces, the plane
and the parting line curves."""
from ..common import short_type
from ..feature_reading import enum_of
from ._parameter import with_role

_DRAFT_TYPE = {0: "FixedPlane", 1: "PartingLine"}
_ANGLE_MODE = {0: "Relative", 1: "Absolute"}
_PARTING_LINE_TYPE = {0: "Fixed", 1: "Moving"}


def _extent(r, definition):
    if definition is None:
        return None
    kind = short_type(definition)
    record = {"type": kind}
    if kind == "TwoSidesAngleExtentDefinition":
        record["angle_one"] = r.get(definition, "angleOne", with_role)
        record["angle_two"] = r.get(definition, "angleTwo", with_role)
    else:
        record["angle"] = r.get(definition, "angle", with_role)
        record["is_symmetric"] = r.get(definition, "isSymmetric", bool)
    return record


def read(r, f):
    draft_type = r.get(f, "draftType", enum_of(_DRAFT_TYPE))
    parting = draft_type == "PartingLine"
    return {
        "draft_type": draft_type,
        "angle_mode": None if parting else r.get(f, "fixedPlaneAngleMode", enum_of(_ANGLE_MODE)),
        "parting_line_type": r.get(f, "partingLineType", enum_of(_PARTING_LINE_TYPE)) if parting else None,
        "is_direction_flipped": r.get(f, "isDirectionFlipped", bool),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
        "extent": _extent(r, r.get(f, "draftDefinition")),
    }


def register(readers):
    readers.add("Draft", read=read, picks=[("inputFaces", "faces"), ("plane", "plane"), ("partingLineCurves", "parting")])
