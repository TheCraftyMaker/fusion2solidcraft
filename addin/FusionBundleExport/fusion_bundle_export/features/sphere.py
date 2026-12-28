"""Sphere: the faces of the feature."""
from ._primitive import read


def register(readers):
    readers.add("Sphere", read=read)
