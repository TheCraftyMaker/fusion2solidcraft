"""Primitive features in a bundle: face records as the add-in writes them, and the context a mapper gets."""

from fusion2solidcraft.bundle import load_bundle
from mapper_support import feature_context
from scbundles import timeline_item
from scfakes import FakeSession

AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def face(surface, point, normal, box=(0, 0, 0, 0, 0, 0), circles=(), **geometry):
    record = {"surface": surface, "point_cm": list(point), "normal": list(normal), "box_cm": list(box),
              "circles": [{"center_cm": list(c), "radius_cm": r} for c, r in circles]}
    record.update(geometry)
    return record


def box_faces(lo, hi, inward=False, skip=()):
    """The planar faces of a box between two corners (cm). `skip` names faces that are absent, as (axis, side)."""
    faces = []
    for axis in range(3):
        for side in (0, 1):
            if (axis, side) in skip:
                continue
            point = [(a + b) / 2 for a, b in zip(lo, hi)]
            low, high = list(lo), list(hi)
            point[axis] = low[axis] = high[axis] = (lo, hi)[side][axis]
            sign = (1 if side else -1) * (-1 if inward else 1)
            faces.append(face("Plane", point, [sign * a for a in AXES[axis]], low + high))
    return faces


def context(make_bundle, kind, faces=None, result=None, **fields):
    """The context of one feature `kind` at timeline index 1. `fields` can give its `props`, its `picks`, the
    parameters of the bundle as `params` and the result bodies of an item before it as `earlier`."""
    body = dict(fields.pop("props", {}))
    params, picks = list(fields.pop("params", ())), list(fields.pop("picks", ()))
    if faces is not None:
        body["faces"] = faces
    feature = {"index": 1, "name": kind + "1", "type": kind, "properties": body, "picks": picks}
    items, earlier = [timeline_item(1, kind + "1", kind)], fields.pop("earlier", None)
    results = {} if result is None else {1: result}
    if earlier is not None:
        items.insert(0, timeline_item(0, "Extrude1", "Extrude"))
        results[0] = earlier
    path = make_bundle(items, features={1: feature}, results=results or None, parameters=params)
    fields.setdefault("session", FakeSession())
    return feature_context(load_bundle(path), 1, params=params, **fields)
