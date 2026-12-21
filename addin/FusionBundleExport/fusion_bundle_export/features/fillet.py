"""Fillet: the type, the tangent-chain flags and, for each edge set, its kind and the values that kind has."""
from ..common import iterate, point, short_type, try_read
from ..feature_reading import enum_of, expr

# FilletFeatureTypes: FilletFeatureType is the plain fillet, which every edge-set kind uses.
_FILLET_TYPE = {0: "Standard", 1: "RuleFillet", 2: "FullRound"}
# SurfaceContinuityTypes.
_CONTINUITY = {0: "Connected", 1: "Tangent", 2: "Curvature"}


def _first_start_point(errors, edge_set):
    """The world point of the start vertex of the first edge: the end of a variable fillet that has the start radius."""
    return try_read(errors, "start vertex of the variable edge set",
                    lambda: point(iterate(edge_set.edges)[0].startVertex.geometry))


def _mid_points(errors, edge_set):
    radii = try_read(errors, "midRadii", lambda: iterate(edge_set.midRadii), [])
    positions = try_read(errors, "midPositions", lambda: iterate(edge_set.midPositions), [])
    return [{"position": expr(p), "radius": expr(r)} for p, r in zip(positions, radii)]


def _edge_set(errors, edge_set):
    kind = short_type(edge_set)
    record = {"type": kind, "radius": None,
              "continuity": try_read(errors, "continuity", lambda: enum_of(_CONTINUITY)(edge_set.continuity))}
    if kind == "ConstantRadiusFilletEdgeSet":
        record["radius"] = try_read(errors, "radius", lambda: expr(edge_set.radius))
    elif kind == "ChordLengthFilletEdgeSet":
        record["chord_length"] = try_read(errors, "chordLength", lambda: expr(edge_set.chordLength))
    elif kind == "VariableRadiusFilletEdgeSet":
        record["start_radius"] = try_read(errors, "startRadius", lambda: expr(edge_set.startRadius))
        record["end_radius"] = try_read(errors, "endRadius", lambda: expr(edge_set.endRadius))
        record["mid_points"] = _mid_points(errors, edge_set)
        record["start_point_cm"] = _first_start_point(errors, edge_set)
    elif kind == "AsymmetricFilletEdgeSet":
        record["offset_one"] = try_read(errors, "offsetOne", lambda: expr(edge_set.offsetOne))
        record["offset_two"] = try_read(errors, "offsetTwo", lambda: expr(edge_set.offsetTwo))
        record["is_flipped"] = try_read(errors, "isFlipped", lambda: bool(edge_set.isFlipped))
    return record


def read(r, f):
    sets = [_edge_set(r.errors, edge_set) for edge_set in iterate(r.get(f, "edgeSets"))]
    return {
        "fillet_feature_type": r.get(f, "filletFeatureType", enum_of(_FILLET_TYPE)),
        "is_g2": r.get(f, "isG2", bool),
        "is_rolling_ball_corner": r.get(f, "isRollingBallCorner", bool),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
        "edge_sets": sets,
    }


def register(readers):
    readers.add("Fillet", read=read, picks=[("edgeSets", "edges")])
