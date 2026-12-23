"""ReplaceFace: the tangent-chain flag and the picks of the target. Fusion's API gives no source faces."""


def read(r, f):
    return {"is_tangent_chain": r.get(f, "isTangentChain", bool)}


def register(readers):
    readers.add("ReplaceFace", read=read, picks=[("targetFaces", "target")])
