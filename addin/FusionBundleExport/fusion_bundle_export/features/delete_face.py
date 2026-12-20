"""DeleteFace: the deleted faces. The type has no property reader."""


def register(readers):
    readers.add("DeleteFace", picks=[("deletedFaces", "faces")])
