"""Records of the chamfer feature and the context that its mapper gets."""

from face_ops_support import CORNERS, edge, expr, feature

EQUAL = "EqualDistanceChamferEdgeSet"
TWO = "TwoDistancesChamferEdgeSet"
ANGLE = "DistanceAndAngleChamferEdgeSet"


def edge_set(kind=EQUAL, **fields):
    """One recorded edge set. A length or angle is given as (expression, value in cm, or radians for an angle)."""
    record = {"type": kind, "distance": ("1 mm", 0.1), "distance_two": None, "angle": None, "is_flipped": None,
              "is_tangent_chain": False}
    record.update(fields)
    return {key: expr(*value) if isinstance(value, tuple) else value for key, value in record.items()}


def two(flipped=False, chain=False):
    return edge_set(TWO, distance_two=("3 mm", 0.3), is_flipped=flipped, is_tangent_chain=chain)


def angled(flipped=False, chain=False):
    return edge_set(ANGLE, distance=("2 mm", 0.2), angle=("30 deg", 0.5236), is_flipped=flipped, is_tangent_chain=chain)


def chamfer_feature(sets=None, picks=None, corner="Chamfer", **props):
    sets = sets if sets is not None else [edge_set()]
    if picks is None:
        picks = [edge(p, role="edges.0") for p in CORNERS[:2]]
    base = {"corner_type": corner, "edge_sets": sets}
    base.update(props)
    return feature("Chamfer", base, picks)
