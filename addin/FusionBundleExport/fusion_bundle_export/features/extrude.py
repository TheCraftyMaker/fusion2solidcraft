"""Extrude: the extents, the taper, the start offset and the thin-wall settings."""
from ..common import short_type
from ..feature_reading import OPERATION, enum_of, expr

_EXTENT_TYPE = {0: "OneSide", 1: "TwoSides", 2: "Symmetric"}
_DIRECTION = {0: "Positive", 1: "Negative", 2: "Symmetric"}


def _extent(definition):
    """An extent definition: its class name and, when it has a distance, the distance as an expression."""
    rec = {"type": short_type(definition)}
    distance = getattr(definition, "distance", None)
    if distance is not None:
        rec["distance"] = expr(distance)
    for flag in ("isFullLength", "isPositiveDirection"):
        if hasattr(definition, flag):
            rec[flag] = bool(getattr(definition, flag))
    if hasattr(definition, "direction"):  # AllExtentDefinition
        rec["direction"] = enum_of(_DIRECTION)(definition.direction)
    return rec


def _start_extent(definition):
    rec = {"type": short_type(definition)}
    offset = getattr(definition, "offset", None)
    if offset is not None:
        rec["offset"] = expr(offset)
    return rec


def read(r, f):
    two = bool(r.get(f, "hasTwoExtents"))
    extent_type = r.get(f, "extentType", enum_of(_EXTENT_TYPE))
    # A TwoSides extent definition has no distance: the two sides are extentOne and extentTwo.
    two_sides = extent_type == "TwoSides"
    props = {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "extent_type": extent_type,
        "has_two_extents": two,
        "extent_one": r.get(f, "extentOne" if two_sides else "extentDefinition", _extent),
        "extent_two": r.get(f, "extentTwo", _extent) if two or two_sides else None,
        "taper_angle_one": r.get(f, "taperAngleOne", expr) if two else r.get(f, "taperAngle", expr),
        "taper_angle_two": r.get(f, "taperAngleTwo", expr) if two else None,
        "start_extent": r.get(f, "startExtent", _start_extent),
        "is_solid": r.get(f, "isSolid", bool),
        "is_thin_extrude": r.get(f, "isThinExtrude", bool),
    }
    if extent_type == "Symmetric" and props["extent_one"] is not None:
        # The symmetric extentDefinition is a DistanceExtentDefinition; the full-length flag is on symmetricExtent.
        full = r.get(f, "symmetricExtent", lambda s: bool(s.isFullLength))
        if full is not None:
            props["extent_one"]["isFullLength"] = full
    if props["is_thin_extrude"]:
        props["thin_wall_thickness_one"] = r.get(f, "thinExtrudeWallThicknessOne", expr)
        props["thin_wall_thickness_two"] = r.get(f, "thinExtrudeWallThicknessTwo", expr) if two else None
    return props


def register(readers):
    readers.add("Extrude", read=read, picks=[("profile", "profile"), ("participantBodies", "participant")])
