"""Thread: the thread data, the end that a length is measured from, and the threaded faces with their ends."""
from ..common import iterate, point
from ..feature_reading import enum_of
from ._thread import thread_record

_LOCATION = {0: "HighEnd", 1: "LowEnd"}
# Points on each edge of a face. A circle square to the axis needs one. A slanted edge needs enough of them to find its end
# within 0.01 mm.
_SAMPLES = 64


def _edge_points(edge):
    evaluator = edge.evaluator
    _, start, end = evaluator.getParameterExtents()
    step = (end - start) / _SAMPLES
    return [point(evaluator.getPointAtParameter(start + step * n)[1]) for n in range(_SAMPLES + 1)]


def _ends(face):
    """The points on the axis of a cylindrical face at its two ends. low is first along the axis of the cylinder."""
    cylinder = face.geometry
    origin, axis = point(cylinder.origin), point(cylinder.axis)
    size = sum(a * a for a in axis) ** 0.5
    axis = [a / size for a in axis]
    along = [sum((p - o) * a for p, o, a in zip(q, origin, axis))
             for edge in iterate(face.edges) for q in _edge_points(edge)]
    if not along:
        raise AttributeError("the face has no edges")
    return {key: [o + a * t for o, a in zip(origin, axis)] for key, t in (("low_cm", min(along)), ("high_cm", max(along)))}


def read(r, f):
    info = r.get(f, "threadInfo")
    thread = thread_record(r, info, f) if info is not None else None
    limited = thread is not None and thread["is_full_length"] is False
    return {
        "thread": thread,
        "location": r.get(f, "threadLocation", enum_of(_LOCATION)) if limited else None,
        "faces": r.get(f, "inputCylindricalFaces", lambda faces: [_ends(x) for x in iterate(faces)]) or [],
    }


def register(readers):
    readers.add("Thread", read=read, picks=[("inputCylindricalFaces", "face")])
