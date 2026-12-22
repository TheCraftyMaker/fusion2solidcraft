"""Loft: the sections in order with their end conditions, the rails or the centerline, and the flags."""
from ..common import READ_ERRORS, iterate, point, short_type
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


def _sections(sections, is_closed):
    """Fusion raises on the end condition of a section that is not at an end of the loft, so only the two ends of an
    open loft have to give one."""
    members = iterate(sections)
    records = []
    for n, section in enumerate(members):
        try:
            condition = _condition(section.endCondition)
        except READ_ERRORS:
            if not is_closed and n in (0, len(members) - 1):
                raise
            condition = None
        records.append({"entity": short_type(section.entity), "condition": condition})
    return records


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
    is_closed = r.get(f, "isClosed", bool)
    return {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "is_solid": r.get(f, "isSolid", bool),
        "is_closed": is_closed,
        "sections": r.get(f, "loftSections", lambda sections: _sections(sections, is_closed)),
        "rails": r.get(f, "centerLineOrRails", _rails),
    }


def register(readers):
    MEMBER_PICKS["LoftSection"] = MEMBER_PICKS["LoftCenterLineOrRail"] = _member_picks
    readers.add("Loft", read=read, picks=[("loftSections", "section"), ("centerLineOrRails", "rail"),
                                          ("participantBodies", "participant")])
