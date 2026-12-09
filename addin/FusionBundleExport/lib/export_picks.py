"""Records the faces, edges and bodies that a feature picks. Read these with the marker just before the feature."""
from .common import iterate, native_token, point, short_type


def as_list(value):
    """A pick property is one entity, a collection, a list or None."""
    if value is None:
        return []
    if hasattr(value, "item") and hasattr(value, "count"):
        return iterate(value)
    if hasattr(value, "objectType"):
        return [value]
    return iterate(value)


def face_pick(face, role=None):
    """World point on the face, surface type and area. The token is for diagnostics: it changes between marker positions."""
    rec = {"kind": "face", "token": face.entityToken, "body_token": native_token(face.body),
           "point_cm": point(face.pointOnFace), "surface": short_type(face.geometry), "area_cm2": face.area}
    return _with_role(rec, role)


def edge_pick(edge, role=None):
    """World point at the middle of the edge, curve type and length."""
    evaluator = edge.evaluator
    _, start, end = evaluator.getParameterExtents()
    _, middle = evaluator.getPointAtParameter((start + end) / 2)
    rec = {"kind": "edge", "token": edge.entityToken, "body_token": native_token(edge.body),
           "point_cm": point(middle), "curve": short_type(edge.geometry), "length_cm": edge.length}
    return _with_role(rec, role)


def body_pick(body, role=None):
    native = getattr(body, "nativeObject", None) or body
    rec = {"kind": "body", "token": native.entityToken, "name": native.name,
           "component": native.parentComponent.name}
    return _with_role(rec, role)


def profile_pick(profile, role=None):
    """A sketch profile has no face point. The centroid and area of the profile stand in for it."""
    props = profile.areaProperties()
    rec = {"kind": "face", "point_cm": point(props.centroid), "surface": "Plane", "area_cm2": props.area, "profile": True}
    return _with_role(rec, role)


def _with_role(rec, role):
    if role:
        rec["role"] = role
    return rec


_READERS = {"BRepFace": face_pick, "BRepEdge": edge_pick, "BRepBody": body_pick, "Profile": profile_pick}


def read_picks(feature, fields):
    """Returns (picks, unreadable). fields is a list of (attribute, role). A fillet edge set gives its edges.

    unreadable lists the type names of picked entities that have no record kind, so the converter can report them."""
    picks, unreadable = [], []
    for attr, role in fields:
        for n, entity in enumerate(as_list(getattr(feature, attr))):
            kind = short_type(entity)
            if kind.endswith("FilletEdgeSet"):
                picks.extend(edge_pick(e, "%s.%d" % (role, n)) for e in as_list(entity.edges))
            elif kind in _READERS:
                picks.append(_READERS[kind](entity, role))
            else:
                unreadable.append(kind)
    return picks, unreadable
