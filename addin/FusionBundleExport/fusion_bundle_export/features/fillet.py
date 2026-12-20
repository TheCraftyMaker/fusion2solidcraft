"""Fillet: the type, the tangent-chain flags and the radius of each edge set."""
from ..common import iterate, short_type
from ..feature_reading import enum_of, expr

_FILLET_TYPE = {0: "Rule", 1: "Constant", 2: "Chord", 3: "Variable", 4: "FullRound"}


def read(r, f):
    sets = []
    for edge_set in iterate(r.get(f, "edgeSets")):
        radius = getattr(edge_set, "radius", None)
        sets.append({"type": short_type(edge_set), "radius": expr(radius) if radius is not None else None})
    return {
        "fillet_feature_type": r.get(f, "filletFeatureType", enum_of(_FILLET_TYPE)),
        "is_g2": r.get(f, "isG2", bool),
        "is_rolling_ball_corner": r.get(f, "isRollingBallCorner", bool),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
        "edge_sets": sets,
    }


def register(readers):
    readers.add("Fillet", read=read, picks=[("edgeSets", "edges")])
