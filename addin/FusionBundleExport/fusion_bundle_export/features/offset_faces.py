"""OffsetFaces: the offset distance."""
from ..feature_reading import expr


def read(r, f):
    return {"distance": r.get(f, "distance", expr)}


def register(readers):
    readers.add("OffsetFaces", read=read, picks=[("inputFaces", "faces")])
