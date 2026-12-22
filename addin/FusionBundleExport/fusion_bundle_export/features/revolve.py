"""Revolve: the extent (an angle on one side, on both sides, symmetric, or up to an object) and the flags."""
from ..common import short_type
from ..feature_reading import OPERATION, enum_of, expr


def _extent(definition):
    """The extent definition: its class name and the fields of that class."""
    kind = short_type(definition)
    rec = {"type": kind}
    if kind == "AngleExtentDefinition":
        rec["angle"] = expr(definition.angle)
        rec["is_symmetric"] = bool(definition.isSymmetric)
    elif kind == "TwoSidesAngleExtentDefinition":
        rec["angle_one"] = expr(definition.angleOne)
        rec["angle_two"] = expr(definition.angleTwo)
    elif kind == "OneSideToExtentDefinition":
        rec["match_shape"] = bool(definition.matchShape)
    return rec


def read(r, f):
    return {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "extent": r.get(f, "extentDefinition", _extent),
        "is_solid": r.get(f, "isSolid", bool),
        "is_project_axis": r.get(f, "isProjectAxis", bool),
    }


def register(readers):
    readers.add("Revolve", read=read, picks=[("profile", "profile"), ("axis", "axis"),
                                             ("participantBodies", "participant"), ("extentDefinition.toEntity", "to")])
