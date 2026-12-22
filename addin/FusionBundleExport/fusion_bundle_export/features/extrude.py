"""Extrude: the extents, the taper, the start and the thin-wall settings."""
from ..common import READ_ERRORS, iterate, point, short_type
from ..feature_reading import OPERATION, enum_of, expr

_EXTENT_TYPE = {0: "OneSide", 1: "TwoSides", 2: "Symmetric"}
_DIRECTION = {0: "Positive", 1: "Negative", 2: "Symmetric"}
_WALL = {0: "Side1", 1: "Center", 2: "Side2"}
_TO_ENTITY = "ToEntityExtentDefinition"


def _entity_geometry(entity):
    """A point of the entity that an extent goes to or starts from, and its normal when it is flat. A positive Fusion
    offset goes along that normal."""
    kind = short_type(entity)
    if kind == "BRepFace" and short_type(entity.geometry) == "Plane":
        found, normal = entity.evaluator.getNormalAtPoint(entity.pointOnFace)
        rec = {"entity_point_cm": point(entity.pointOnFace)}
        return dict(rec, entity_normal=point(normal)) if found else rec
    if kind == "ConstructionPlane":
        return {"entity_point_cm": point(entity.geometry.origin), "entity_normal": point(entity.geometry.normal)}
    if kind == "BRepVertex":
        return {"entity_point_cm": point(entity.geometry)}
    return {}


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
    if rec["type"] == _TO_ENTITY:
        rec["offset"] = expr(definition.offset)
        rec["is_chained"] = bool(definition.isChained)
        rec["is_minimum_solution"] = bool(definition.isMinimumSolution)
        rec.update(_entity_geometry(definition.entity))
    return rec


def _start_extent(definition):
    rec = {"type": short_type(definition)}
    offset = getattr(definition, "offset", None)
    if offset is not None:
        rec["offset"] = expr(offset)
    if rec["type"] == "FromEntityStartDefinition":
        rec.update(_entity_geometry(definition.entity))
    return rec


def _has_holes(profile):
    """True when a profile that the thin extrude walls has an inner loop. A Path of curves has no loops."""
    items = [profile] if hasattr(profile, "profileLoops") else iterate(profile)
    return any(getattr(p, "profileLoops", None) is not None and p.profileLoops.count > 1 for p in items)


def _first_side(f):
    """The attribute that holds the first side of a one-sided or symmetric extrude. Fusion gives a to-entity extent as a
    retired class in extentDefinition, so that one comes from extentOne."""
    try:
        return "extentOne" if short_type(f.extentOne) == _TO_ENTITY else "extentDefinition"
    except READ_ERRORS:
        return "extentDefinition"


def read(r, f):
    two = bool(r.get(f, "hasTwoExtents"))
    extent_type = r.get(f, "extentType", enum_of(_EXTENT_TYPE))
    # A TwoSides extent definition has no distance: the two sides are extentOne and extentTwo.
    two_sides = extent_type == "TwoSides"
    props = {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "extent_type": extent_type,
        "has_two_extents": two,
        "extent_one": r.get(f, "extentOne" if two_sides else _first_side(f), _extent),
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
        props["thin_profile_has_holes"] = r.get(f, "profile", _has_holes)
        props["thin_wall_location_one"] = r.get(f, "thinExtrudeWallLocationOne", enum_of(_WALL))
        if two:
            props["thin_wall_location_two"] = r.get(f, "thinExtrudeWallLocationTwo", enum_of(_WALL))
        props["thin_wall_thickness_one"] = r.get(f, "thinExtrudeWallThicknessOne", expr)
        props["thin_wall_thickness_two"] = r.get(f, "thinExtrudeWallThicknessTwo", expr) if two else None
    return props


def register(readers):
    readers.add("Extrude", read=read, picks=[("profile", "profile"), ("participantBodies", "participant"),
                                          ("extentOne.entity", "to"), ("extentTwo.entity", "to2"),
                                          ("startExtent.entity", "from")])
