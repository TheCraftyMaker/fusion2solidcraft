"""Emboss: the depth, the position and the rotation."""
from ..feature_reading import expr


def read(r, f):
    return {
        "depth": r.get(f, "depth", expr),
        "horizontal_distance": r.get(f, "horizontalDistance", expr),
        "vertical_distance": r.get(f, "verticalDistance", expr),
        "rotation_angle": r.get(f, "rotationAngle", expr),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
    }


def register(readers):
    readers.add("Emboss", read=read, picks=[("inputFaces", "faces"), ("profiles", "profiles")])
