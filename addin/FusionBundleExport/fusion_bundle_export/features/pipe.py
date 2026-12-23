"""Pipe: the path, the section and the distances along the path."""
from ..feature_reading import OPERATION, enum_of, expr
from ._pattern import path_picks

SECTION_TYPE = {0: "Circular", 1: "Square", 2: "Triangular"}


def read(r, f):
    return {
        "operation": r.get(f, "operation", enum_of(OPERATION)),
        "path": path_picks(r, f),
        "path_closed": r.get(f, "path", lambda path: bool(path.isClosed)),
        "distance_one": r.get(f, "distanceOne", expr),
        "distance_two": r.get(f, "distanceTwo", expr),
        "section_type": r.get(f, "sectionType", enum_of(SECTION_TYPE)),
        "section_size": r.get(f, "sectionSize", expr),
        "is_hollow": r.get(f, "isHollow", bool),
        "section_thickness": r.get(f, "sectionThickness", expr),
    }


def register(readers):
    readers.add("Pipe", read=read, picks=[("participantBodies", "participant")])
