"""Shell: the type and the two wall thicknesses."""
from ..feature_reading import enum_of, expr

_SHELL_TYPE = {0: "Sharp", 1: "Rounded"}


def read(r, f):
    return {
        "shell_type": r.get(f, "shellType", enum_of(_SHELL_TYPE)),
        "inside_thickness": r.get(f, "insideThickness", expr),
        "outside_thickness": r.get(f, "outsideThickness", expr),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
    }


def register(readers):
    readers.add("Shell", read=read, picks=[("inputEntities", "inputs")])
