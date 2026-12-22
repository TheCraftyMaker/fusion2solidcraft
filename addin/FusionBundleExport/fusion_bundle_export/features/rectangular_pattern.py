"""Rectangular Pattern: the quantities, distances and directions of the two directions."""
from ..common import point
from ..feature_reading import enum_of
from . import _pattern as pat


def read(r, f):
    props = pat.pattern_properties(r, f)
    props.update({
        "quantity_one": r.get(f, "quantityOne", pat.param),
        "quantity_two": r.get(f, "quantityTwo", pat.param),
        "distance_one": r.get(f, "distanceOne", pat.param),
        "distance_two": r.get(f, "distanceTwo", pat.param),
        "direction_one": r.get(f, "directionOne", point),
        "direction_two": r.get(f, "directionTwo", point),
        "symmetric_one": r.get(f, "isSymmetricInDirectionOne", bool),
        "symmetric_two": r.get(f, "isSymmetricInDirectionTwo", bool),
        "distance_type": r.get(f, "patternDistanceType", enum_of(pat.DISTANCE_TYPE)),
    })
    return props


def register(readers):
    readers.add("RectangularPattern", read=read,
                picks=[pat.INPUT_PICKS, ("directionOneEntity", "direction_one"), ("directionTwoEntity", "direction_two")])
