"""Circular Pattern: the quantity, the total angle and the axis."""
from . import _pattern as pat


def read(r, f):
    props = pat.pattern_properties(r, f)
    props.update({
        "quantity": r.get(f, "quantity", pat.param),
        "total_angle": r.get(f, "totalAngle", pat.param),
        "symmetric": r.get(f, "isSymmetric", bool),
        "axis_line": r.get(f, "axis", pat.axis_line),
    })
    return props


def register(readers):
    readers.add("CircularPattern", read=read, picks=[pat.INPUT_PICKS, ("axis", "axis")])
