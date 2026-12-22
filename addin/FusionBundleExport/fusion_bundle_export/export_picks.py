"""Records the faces, edges, bodies, features and occurrences that a feature picks. Read these with the marker just before the feature."""
from .common import READ_ERRORS, iterate, native_token, point, short_type

# A pick that cannot be read: a failed Fusion read, or a sketch curve that is not in its own sketch.
PICK_ERRORS = READ_ERRORS + (ValueError,)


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
    """World point at the middle of the edge, curve type and length.

    A closed edge (a circle) has its seam at the middle of a parameter range that is symmetric about zero, and a point
    there also lies on the seam edge of the face. So a closed edge gives the point a quarter of the way along."""
    evaluator = edge.evaluator
    _, start, end = evaluator.getParameterExtents()
    _, first = evaluator.getPointAtParameter(start)
    _, last = evaluator.getPointAtParameter(end)
    closed = max(abs(a - b) for a, b in zip(point(first), point(last))) < 1e-9
    _, middle = evaluator.getPointAtParameter(start + (end - start) * (0.25 if closed else 0.5))
    rec = {"kind": "edge", "token": edge.entityToken, "body_token": native_token(edge.body),
           "point_cm": point(middle), "curve": short_type(edge.geometry), "length_cm": edge.length}
    return _with_role(rec, role)


def body_pick(body, role=None):
    native = getattr(body, "nativeObject", None) or body
    rec = {"kind": "body", "token": native.entityToken, "name": native.name,
           "component": native.parentComponent.name}
    return _with_role(rec, role)


def profile_pick(profile, role=None):
    """A sketch profile: the timeline index of its sketch, a world point inside the region and the area. The centroid
    that Fusion gives is in sketch space, so it goes through the sketch transform."""
    sketch = profile.parentSketch
    props = profile.areaProperties()
    rec = {"kind": "profile", "sketch_index": sketch.timelineObject.index,
           "point_cm": point(sketch.sketchToModelSpace(props.centroid)), "area_cm2": props.area}
    return _with_role(rec, role)


_SKETCH_CURVES = ("SketchLine", "SketchArc", "SketchCircle", "SketchEllipse", "SketchEllipticalArc", "SketchFittedSpline",
                  "SketchFixedSpline", "SketchConicCurve", "SketchText")


def sketch_curve_pick(curve, role=None):
    """A curve or text of a sketch, named as the sketch record names it: the timeline index of the sketch and the
    curve id ('cN', the position in sketchCurves, texts after the curves). The point is in world coordinates."""
    sketch = curve.parentSketch
    curves = iterate(sketch.sketchCurves)
    ids = ["c%d" % n for n in range(len(curves))] + ["c%d" % (len(curves) + n) for n in range(len(iterate(sketch.sketchTexts)))]
    ordered = curves + iterate(sketch.sketchTexts)
    cid = ids[[e.entityToken for e in ordered].index(curve.entityToken)]
    if short_type(curve) == "SketchText":
        box = curve.boundingBox  # SketchText.position does not read for every text
        lo, hi = box.minPoint, box.maxPoint
        center = lo  # the API returns a new Point3D on each read, so changing it is safe
        center.x, center.y, center.z = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2
        world = sketch.sketchToModelSpace(center)
    else:
        evaluator = curve.worldGeometry.evaluator
        _, start, end = evaluator.getParameterExtents()
        _, world = evaluator.getPointAtParameter((start + end) / 2)
    rec = {"kind": "sketch_curve", "sketch_index": sketch.timelineObject.index, "curve_id": cid, "point": point(world)}
    return _with_role(rec, role)


def _geometry(obj, build):
    """A record built from obj.geometry, or {} when Fusion cannot give the geometry."""
    try:
        return build(obj.geometry)
    except READ_ERRORS:
        return {}


def point_pick(p, role=None):
    """A bare Point3D, as a definition gives it: a world point in cm."""
    return _with_role({"kind": "point", "point_cm": point(p)}, role)


def vertex_pick(vertex, role=None):
    rec = {"kind": "vertex", "token": vertex.entityToken, "body_token": native_token(vertex.body),
           "point_cm": point(vertex.geometry)}
    return _with_role(rec, role)


def plane_pick(plane, role=None):
    """A construction or origin plane by name, with its origin and normal in world cm when Fusion gives them."""
    rec = {"kind": "plane", "token": plane.entityToken, "name": plane.name}
    rec.update(_geometry(plane, lambda g: {"origin_cm": point(g.origin), "normal": point(g.normal)}))
    return _with_role(rec, role)


def axis_pick(axis, role=None):
    rec = {"kind": "axis", "token": axis.entityToken, "name": axis.name}
    rec.update(_geometry(axis, lambda g: {"origin_cm": point(g.origin), "direction": point(g.direction)}))
    return _with_role(rec, role)


def construct_point_pick(construct_point, role=None):
    rec = {"kind": "construct_point", "token": construct_point.entityToken, "name": construct_point.name}
    rec.update(_geometry(construct_point, lambda g: {"point_cm": point(g)}))
    return _with_role(rec, role)


def feature_pick(feature, role=None):
    """A feature that another feature takes as input: its place in the timeline and its name."""
    return _with_role({"kind": "feature", "index": feature.timelineObject.index, "name": feature.name}, role)


def occurrence_pick(occurrence, role=None):
    return _with_role({"kind": "occurrence", "name": occurrence.name, "component": occurrence.component.name}, role)


def _with_role(rec, role):
    if role:
        rec["role"] = role
    return rec


_READERS = {"BRepFace": face_pick, "BRepEdge": edge_pick, "BRepBody": body_pick, "Profile": profile_pick,
            "BRepVertex": vertex_pick, "Point3D": point_pick, "ConstructionPlane": plane_pick, "ConstructionAxis": axis_pick,
            "ConstructionPoint": construct_point_pick, "Occurrence": occurrence_pick}
_READERS.update((name, sketch_curve_pick) for name in _SKETCH_CURVES)


def pick_reader(kind):
    """The function that records an entity of this Fusion type as a pick, or None for a type with no record."""
    if kind not in _READERS and kind.endswith("Feature"):
        return feature_pick
    return _READERS.get(kind)


def _attribute(feature, path):
    """The value at an attribute path such as `extentDefinition.entity`. The first attribute must exist. A later one that
    the object does not have gives None: the extent definition of one feature type has the entity, another does not."""
    first, *rest = path.split(".")
    value = getattr(feature, first)
    for name in rest:
        if value is None:
            return None
        try:
            value = getattr(value, name)
        except AttributeError:
            return None
    return value


# A picked object that holds its entities, such as a loft section. A feature module adds its type here. The function takes
# the object and the role `<role>.<n>` and returns (picks, unreadable).
MEMBER_PICKS = {}


def read_picks(feature, fields):
    """Returns (picks, unreadable). fields is a list of (attribute, role).
    A fillet or chamfer edge set gives its edges, and an edge set that gives none is listed as unreadable.
    An attribute can be a dotted path to an attribute of an attribute.

    unreadable lists the type names of picked entities that have no record kind, so the converter can report them."""
    picks, unreadable = [], []
    for attr, role in fields:
        for n, entity in enumerate(as_list(_attribute(feature, attr))):
            kind = short_type(entity)
            if kind == "PathEntity":  # an open profile is a Path of sketch curves
                entity = entity.entity
                kind = short_type(entity)
            if kind.endswith("EdgeSet"):
                edges = as_list(entity.edges)
                picks.extend(edge_pick(e, "%s.%d" % (role, n)) for e in edges)
                if not edges:
                    unreadable.append(kind + " with no edges")
            elif kind in MEMBER_PICKS:
                found, missing = MEMBER_PICKS[kind](entity, "%s.%d" % (role, n))
                picks.extend(found)
                unreadable.extend(missing)
            elif pick_reader(kind):
                try:
                    picks.append(pick_reader(kind)(entity, role))
                except PICK_ERRORS:
                    unreadable.append(kind)
            else:
                unreadable.append(kind)
    return picks, unreadable
