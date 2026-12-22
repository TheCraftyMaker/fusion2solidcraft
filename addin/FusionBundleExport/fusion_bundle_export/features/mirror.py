"""Mirror: the mirror plane, the combine flag and the type of the input entities."""
from . import _pattern as pat


def read(r, f):
    props = pat.common_properties(r, f, elements_needed=False)
    props.update({
        "entity_type": r.get(f, "inputEntities", pat.mirror_entity_type),
        "is_combine": r.get(f, "isCombine", bool),
        "plane_geometry": r.get(f, "mirrorPlane", pat.plane_geometry),
    })
    return props


def register(readers):
    readers.add("Mirror", read=read, picks=[pat.INPUT_PICKS, ("mirrorPlane", "plane")])
