"""Torus: the faces of the feature."""
from ._primitive import read


def register(readers):
    readers.add("Torus", read=read)
