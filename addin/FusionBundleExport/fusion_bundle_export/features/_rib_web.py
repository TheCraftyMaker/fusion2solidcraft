"""The fields that a rib and a web have in common. The curves are picks with the role `curve`, in the order of the chain."""
from ..feature_reading import enum_of
from ._parameter import with_role

EXTENT_TYPE = {0: "ToNext", 1: "Distance"}
CURVES = ("curves", "curve")


def common(r, f):
    return {
        "thickness": r.get(f, "thickness", with_role),
        "is_symmetric": r.get(f, "isSymmetric", bool),
        "is_flipped": r.get(f, "isFlipped", bool),
        "is_thickness_from_top": r.get(f, "isThicknessFromTop", bool),
        "extent_type": r.get(f, "extentType", enum_of(EXTENT_TYPE)),
        "depth": r.get(f, "depth", with_role),
        "draft_angle": r.get(f, "draftAngle", with_role),
        "fillet_radius": r.get(f, "filletRadius", with_role),
    }
