"""SplitFace: the split type, and the picks of the faces to split, the splitting tool and the direction."""
from ..feature_reading import enum_of

_SPLIT_TYPE = {0: "SurfaceIntersection", 1: "AlongVector", 2: "ClosestPoint"}


def read(r, f):
    return {
        "split_type": r.get(f, "splitType", enum_of(_SPLIT_TYPE)),
        "is_splitting_tool_extended": r.get(f, "isSplittingToolExtended", bool),
    }


def register(readers):
    readers.add("SplitFace", read=read,
                picks=[("facesToSplit", "faces"), ("splittingTool", "tool"), ("directionEntity", "direction")])
