"""Chamfer: the corner type, and for each edge set its type, distances, angle, flip and tangent-chain flags."""
from ..common import iterate, short_type
from ..feature_reading import Reader, enum_of, expr

_CORNER_TYPE = {0: "Chamfer", 1: "Miter", 2: "Blend"}


def _edge_set(edge_set):
    """One edge set. A member that the set type does not have is null: an equal-distance set has no angle."""
    reader = Reader()

    def length(attr):
        parameter = getattr(edge_set, attr, None)
        return expr(parameter) if parameter is not None else None

    record = {
        "type": short_type(edge_set),
        "distance": length("distance") or length("distanceOne"),
        "distance_two": length("distanceTwo"),
        "angle": length("angle"),
        "is_flipped": reader.get(edge_set, "isFlipped", bool) if hasattr(edge_set, "isFlipped") else None,
        "is_tangent_chain": reader.get(edge_set, "isTangentChain", bool),
    }
    return record, reader.errors


def read(r, f):
    sets = []
    for edge_set in iterate(r.get(f, "edgeSets")):
        record, errors = _edge_set(edge_set)
        sets.append(record)
        r.errors.extend("edge set: " + e for e in errors)
    return {"corner_type": r.get(f, "cornerType", enum_of(_CORNER_TYPE)), "edge_sets": sets}


def register(readers):
    readers.add("Chamfer", read=read, picks=[("edgeSets", "edges")])
