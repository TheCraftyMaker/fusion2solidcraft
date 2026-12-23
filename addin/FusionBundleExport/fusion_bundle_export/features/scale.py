"""Scale: uniform or non-uniform factors, the point that the scale is about, and the picked bodies."""
from ..common import READ_ERRORS, point
from ._parameter import with_role


def _origin(r, f):
    """The point as a world position: a sketch point has its own coordinates in sketch space."""
    reference = r.get(f, "point")
    if reference is None:
        return None
    try:
        world = getattr(reference, "worldGeometry", None) or reference.geometry
        return point(world)
    except READ_ERRORS as exc:
        r.errors.append("point: %s" % type(exc).__name__)
        return None


def read(r, f):
    uniform = r.get(f, "isUniform", bool)
    return {
        "is_uniform": uniform,
        "origin_cm": _origin(r, f),
        "factor": r.get(f, "scaleFactor", with_role) if uniform else None,
        "factors": None if uniform else [r.get(f, attr, with_role) for attr in ("xScale", "yScale", "zScale")],
    }


def register(readers):
    readers.add("Scale", read=read, picks=[("inputEntities", "bodies")])
