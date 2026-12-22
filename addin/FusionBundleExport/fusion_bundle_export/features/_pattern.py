"""What the pattern and mirror readers share: model parameters, pattern elements, and the geometry of axes and planes."""
from ..common import iterate, matrix, point, short_type, try_read
from ..export_picks import PICK_ERRORS, pick_reader
from ..feature_reading import enum_of

INPUT_PICKS = ("inputEntities", "inputs")

ENTITY_TYPE = {0: "Faces", 1: "Features", 2: "Bodies", 3: "Occurrences", 4: "ConstructionGeometry"}
COMPUTE_OPTION = {0: "Optimized", 1: "Identical", 2: "Adjust"}
DISTANCE_TYPE = {0: "Extent", 1: "Spacing"}

_SHAPE_ENTITY_TYPE = {"BRepFace": "Faces", "BRepBody": "Bodies", "Occurrence": "Occurrences"}

# Axis geometry by class name: the attributes that give the origin and the direction.
_LINE_GEOMETRY = {"InfiniteLine3D": ("origin", "direction"), "Circle3D": ("center", "normal"), "Arc3D": ("center", "normal"),
                  "Cylinder": ("origin", "axis"), "Cone": ("origin", "axis"), "Torus": ("origin", "axis")}


def param(p):
    return {"expression": p.expression, "value": p.value, "name": p.name}


def element(e):
    return {"id": int(e.id), "suppressed": bool(e.isSuppressed), "transform": matrix(e.transform)}


def elements(e_list):
    return [element(e) for e in iterate(e_list)]


def common_properties(r, f, elements_needed=True):
    """The properties that all four types have, except entity_type of a mirror (see mirror_entity_type).

    The converter does not send the compute option, and a mirror does not use its elements, so a failed read of these
    gives null and no read error."""
    compute = try_read([], "patternComputeOption", lambda: enum_of(COMPUTE_OPTION)(f.patternComputeOption))
    if elements_needed:
        found = r.get(f, "patternElements", elements)
    else:
        found = try_read([], "patternElements", lambda: elements(f.patternElements))
    return {"compute_option": compute, "elements": found}


def pattern_properties(r, f):
    props = common_properties(r, f)
    props["entity_type"] = r.get(f, "patternEntityType", enum_of(ENTITY_TYPE))
    return props


def mirror_entity_type(inputs):
    """The entity type of a mirror, from the first input entity."""
    items = iterate(inputs)
    if not items:
        return None
    kind = short_type(items[0])
    if kind in _SHAPE_ENTITY_TYPE:
        return _SHAPE_ENTITY_TYPE[kind]
    if kind.startswith("Construction"):
        return "ConstructionGeometry"
    return "Features" if kind.endswith("Feature") else None


def _line(geometry):
    kind = short_type(geometry)
    if kind == "Line3D":
        start, end = geometry.startPoint, geometry.endPoint
        return {"origin_cm": point(start), "direction": [b - a for a, b in zip(point(start), point(end))]}
    if kind in _LINE_GEOMETRY:
        origin, direction = _LINE_GEOMETRY[kind]
        return {"origin_cm": point(getattr(geometry, origin)), "direction": point(getattr(geometry, direction))}
    return None


def axis_line(axis):
    """Origin (cm) and direction of an axis, a linear or circular edge, a revolved face or a sketch line. None for any
    other entity."""
    kind = short_type(axis)
    if kind in ("ConstructionAxis", "BRepEdge", "BRepFace"):
        return _line(axis.geometry)
    if kind == "SketchLine":
        return _line(axis.worldGeometry)
    return None


def plane_geometry(plane):
    """Origin (cm) and normal of a construction plane or a planar face. None for any other entity."""
    if short_type(plane) not in ("ConstructionPlane", "BRepFace"):
        return None
    geometry = plane.geometry
    if short_type(geometry) != "Plane":
        return None
    return {"origin_cm": point(geometry.origin), "normal": point(geometry.normal)}


def path_picks(r, f, attr="path"):
    """The picks of the curves of the path at `attr`, in order. None when the feature has no such path, and None with a
    read error when one curve has no record."""
    curve_type = None
    try:
        path = getattr(f, attr)
        if path is None:
            return None
        picks = []
        for entity in iterate(path):
            curve = entity.entity
            curve_type = short_type(curve)
            reader = pick_reader(curve_type)
            if reader is None:
                raise ValueError(curve_type)
            pick = reader(curve, "path")
            pick["opposed"] = bool(entity.isOpposedToEntity)
            picks.append(pick)
            curve_type = None
        return picks
    except PICK_ERRORS as exc:
        r.errors.append("%s: %s" % (attr, curve_type or type(exc).__name__))
        return None
