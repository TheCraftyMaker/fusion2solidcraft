"""Sweep: the path, the guide rail, the orientation, the twist, the taper and the distances along the path.

A taper is an offset of the profile, and SolidCraft has only a scale. The two agree for a circle on a straight path.
For this case, the record holds the circle of the profile and the line of the path."""
from ..common import iterate, point, short_type
from ..export_picks import PICK_ERRORS
from ..feature_reading import OPERATION, enum_of, expr
from ._pattern import path_picks

ORIENTATION = {0: "Parallel", 1: "Perpendicular"}
PROFILE_SCALING = {0: "Scale", 1: "Stretch", 2: "NoScaling"}


def _or_none(getter):
    """The value of getter(), or None when the sweep does not have it."""
    try:
        return getter()
    except PICK_ERRORS:
        return None


def _taper_circle(feature):
    """The centre and radius of the profile when it is one circle."""
    profile = feature.profile
    if short_type(profile) != "Profile":
        return None
    loops = iterate(profile.profileLoops)
    curves = iterate(loops[0].profileCurves) if len(loops) == 1 else []
    geometry = curves[0].sketchEntity.worldGeometry if len(curves) == 1 else None
    if geometry is None or short_type(geometry) != "Circle3D":
        return None
    return {"center_cm": point(geometry.center), "radius_cm": geometry.radius}


def _path_line(feature):
    """The ends of the path when it is one straight line."""
    entities = iterate(feature.path)
    # PathEntity.curve is a NURBS curve for every entity; the sketch curve or edge keeps its line.
    entity = entities[0].entity if len(entities) == 1 else None
    geometry = entity and getattr(entity, "worldGeometry" if short_type(entity) == "SketchLine" else "geometry")
    if geometry is None or short_type(geometry) != "Line3D":
        return None
    return {"start_cm": point(geometry.startPoint), "end_cm": point(geometry.endPoint)}


def read(r, f):
    props = {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "is_solid": r.get(f, "isSolid", bool),
        "distance_one": r.get(f, "distanceOne", expr),
        "distance_two": r.get(f, "distanceTwo", expr),
        "path": path_picks(r, f),
        "path_closed": r.get(f, "path", lambda path: bool(path.isClosed)),
        "guide_rail": path_picks(r, f, "guideRail"),
        "guide_surfaces": r.get(f, "guideSurfaces", lambda faces: len(iterate(faces))),
        "profile_scaling": r.get(f, "profileScaling", enum_of(PROFILE_SCALING)),
        "taper_circle": _or_none(lambda: _taper_circle(f)),
        "path_line": _or_none(lambda: _path_line(f)),
    }
    # A guide rail or surface sets the turn and size of the profile, and Fusion raises for the orientation beside one.
    guided = props["guide_rail"] is not None or bool(props["guide_surfaces"])
    for key, attr, convert in (("orientation", "orientation", enum_of(ORIENTATION)), ("twist_angle", "twistAngle", expr),
                               ("taper_angle", "taperAngle", expr)):
        props[key] = None if guided else r.get(f, attr, convert)
    return props


def register(readers):
    readers.add("Sweep", read=read, picks=[("profile", "profile"), ("participantBodies", "participant")])
