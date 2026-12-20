"""Combine: the operation and the two keep flags."""
from ..feature_reading import OPERATION, enum_of


def read(r, f):
    return {"operation": r.get(f, "operation", enum_of(OPERATION)),
            "is_keep_tool_bodies": r.get(f, "isKeepToolBodies", bool),
            "is_new_component": r.get(f, "isNewComponent", bool)}


def register(readers):
    readers.add("Combine", read=read, picks=[("targetBody", "target"), ("toolBodies", "tools")])
