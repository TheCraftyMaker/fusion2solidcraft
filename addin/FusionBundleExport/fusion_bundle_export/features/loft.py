"""Loft: the sections in order with their end conditions, the rails or the centerline, and the flags."""
from ..common import iterate, point, short_type
from ..export_picks import MEMBER_PICKS, PICK_ERRORS, as_list, pick_reader
from ..feature_reading import OPERATION, enum_of, expr


def _condition(condition):
    """The end condition of the first or the last section. Fusion gives none for a section in between."""
    if condition is None:
        return None
    rec = {"type": short_type(condition)}
    for name in ("angle", "weight"):
        parameter = getattr(condition, name, None)
        if parameter is not None:
            rec[name] = expr(parameter)
    return rec


def _sections(sections):
    return [{"entity": short_type(s.entity), "condition": _condition(s.endCondition)} for s in iterate(sections)]


def _rails(rails):
    return [{"entity": short_type(r.entity), "is_centerline": bool(r.isCenterLine)} for r in iterate(rails)]


def _sketch_point_pick(sketch_point, role):
    return {"kind": "point", "sketch_index": sketch_point.parentSketch.timelineObject.index,
            "point_cm": point(sketch_point.worldGeometry), "role": role}


def _entities(entity):
    """The entities of a section or a rail: a path holds its curves and edges, a collection holds several profiles."""
    kind = short_type(entity)
    if kind == "Path":
        return [member.entity for member in iterate(entity)]
    if kind == "ObjectCollection":
        return as_list(entity)
    return [entity]


def _member_picks(holder, role):
    """The picks of a loft section, rail or centerline, all with the same role."""
    picks, unreadable = [], []
    for entity in _entities(holder.entity):
        kind = short_type(entity)
        read_one = _sketch_point_pick if kind == "SketchPoint" else pick_reader(kind)
        if read_one is None:
            unreadable.append(kind)
            continue
        try:
            picks.append(read_one(entity, role))
        except PICK_ERRORS:
            unreadable.append(kind)
    return picks, unreadable


def read(r, f):
    return {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "is_solid": r.get(f, "isSolid", bool),
        "is_closed": r.get(f, "isClosed", bool),
        "sections": r.get(f, "loftSections", _sections),
        "rails": r.get(f, "centerLineOrRails", _rails),
    }


def register(readers):
    MEMBER_PICKS["LoftSection"] = MEMBER_PICKS["LoftCenterLineOrRail"] = _member_picks
    readers.add("Loft", read=read, picks=[("loftSections", "section"), ("centerLineOrRails", "rail"),
                                          ("participantBodies", "participant")])
