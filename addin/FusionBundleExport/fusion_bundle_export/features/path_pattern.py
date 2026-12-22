"""Pattern on Path: the quantity, the distance, the start point, the direction flags and the path curves."""
from ..feature_reading import enum_of
from . import _pattern as pat


def read(r, f):
    props = pat.pattern_properties(r, f)
    props.update({
        "quantity": r.get(f, "quantity", pat.param),
        "distance": r.get(f, "distance", pat.param),
        "start_point": r.get(f, "startPoint", float),
        "flip": r.get(f, "isFlipDirection", bool),
        "along_path": r.get(f, "isOrientationAlongPath", bool),
        "symmetric": r.get(f, "isSymmetric", bool),
        "distance_type": r.get(f, "patternDistanceType", enum_of(pat.DISTANCE_TYPE)),
        "path": pat.path_picks(r, f),
    })
    return props


def register(readers):
    readers.add("PathPattern", read=read, picks=[pat.INPUT_PICKS])
