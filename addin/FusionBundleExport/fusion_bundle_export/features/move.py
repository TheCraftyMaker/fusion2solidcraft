"""Move: the transform matrix."""
from ..common import matrix


def read(r, f):
    return {"transform": r.get(f, "transform", matrix)}


def register(readers):
    readers.add("Move", read=read, picks=[("inputEntities", "inputs")])
