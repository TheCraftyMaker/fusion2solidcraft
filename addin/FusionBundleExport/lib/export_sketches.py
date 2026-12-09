"""One sketches/<index>.json per sketch: curves, points, constraints and dimensions in sketch space."""
from .common import iterate, matrix, native_token, point, short_type

# Entity attributes of each constraint and dimension class, in Fusion API names.
_CONSTRAINT_ATTRS = {
    "SymmetryConstraint": ("entityOne", "entityTwo", "symmetryLine"),
    "CoincidentConstraint": ("point", "entity"),
    "PerpendicularConstraint": ("lineOne", "lineTwo"),
    "ParallelConstraint": ("lineOne", "lineTwo"),
    "CollinearConstraint": ("lineOne", "lineTwo"),
    "HorizontalConstraint": ("line",),
    "VerticalConstraint": ("line",),
    "MidPointConstraint": ("point", "midPointCurve"),
    "TangentConstraint": ("curveOne", "curveTwo"),
    "ConcentricConstraint": ("entityOne", "entityTwo"),
    "OffsetConstraint": ("parentCurves", "childCurves"),
    "EqualConstraint": ("curveOne", "curveTwo"),
    "CoincidentToSurfaceConstraint": ("point",),
    "FixConstraint": ("entity",),
    "SmoothConstraint": ("curveOne", "curveTwo"),
    "PolygonConstraint": ("lines",),
    "CircularPatternConstraint": ("entities",),
    "RectangularPatternConstraint": ("entities",),
}
_DIMENSION_ATTRS = (
    "entityOne", "entityTwo", "entity", "line", "lineOne", "lineTwo", "circleOne", "circleTwo", "ellipse",
    "arc", "circle", "parentCurves", "childCurves",
)


def _arc_fields(g):
    return {"center": point(g.center), "normal": point(g.normal), "radius": g.radius,
            "start_angle": g.startAngle, "end_angle": g.endAngle, "reference_vector": point(g.referenceVector),
            "start": point(g.startPoint), "end": point(g.endPoint)}


def _ellipse_fields(g):
    return {"center": point(g.center), "normal": point(g.normal), "major_axis": point(g.majorAxis),
            "major_radius": g.majorRadius, "minor_radius": g.minorRadius}


def _nurbs_fields(g):
    ok, control_points, degree, knots, rational, weights, periodic = g.getData()
    if not ok:
        raise ValueError("NurbsCurve3D.getData failed")
    return {"degree": degree, "control_points": [point(p) for p in control_points], "knots": list(knots),
            "weights": list(weights) if rational else None, "periodic": bool(periodic), "closed": bool(g.isClosed)}


_TYPED_CURVES = ("SketchLine", "SketchArc", "SketchCircle", "SketchEllipse", "SketchEllipticalArc", "SketchText")


def _geometry(kind, c):
    g = c.geometry
    if kind == "SketchLine":
        return {"start": point(g.startPoint), "end": point(g.endPoint)}
    if kind == "SketchArc":
        return _arc_fields(g)
    if kind == "SketchCircle":
        return {"center": point(g.center), "normal": point(g.normal), "radius": g.radius}
    if kind == "SketchEllipse":
        return _ellipse_fields(g)
    if kind == "SketchEllipticalArc":
        # EllipticalArc3D has no startPoint or endPoint, so the ends come from the sketch points of the curve.
        fields = _ellipse_fields(g)
        fields.update(start_angle=g.startAngle, end_angle=g.endAngle, start=point(c.startSketchPoint.geometry),
                      end=point(c.endSketchPoint.geometry))
        return fields
    return _nurbs_fields(g)


def _unsupported_geometry():
    """An empty periodic NURBS record. The converter finds no usable control points and reports the curve as not supported."""
    return {"degree": 0, "control_points": [], "knots": [], "weights": None, "periodic": True, "closed": False}


def _try(errors, what, read, default=None):
    """The value of read(), or the default when it raises. The cause is added to errors."""
    try:
        return read()
    except Exception as exc:
        errors.append("%s: %s" % (what, type(exc).__name__))
        return default


def _curve_record(cid, c, errors):
    kind = short_type(c)
    flags = {"construction": bool(c.isConstruction), "reference": bool(c.isReference)}
    geometry = _try(errors, "%s geometry" % cid, lambda: _geometry(kind, c))
    if geometry is None:
        # A typed curve type with no geometry fails the schema, so the type name changes and the converter reports a loss.
        name = "Unreadable" + kind if kind in _TYPED_CURVES else kind
        return {"id": cid, "type": name, **flags, "geometry": _unsupported_geometry(), "projected_from": None}
    return {"id": cid, "type": kind, **flags, "geometry": geometry,
            "projected_from": _source(c) if c.isReference else None}


_SOURCE_KINDS = {"BRepEdge": ("edge", "pointOnEdge"), "BRepFace": ("face", "pointOnFace"),
                 "BRepVertex": ("vertex", "geometry")}


def _source(curve):
    """The picked edge, face or vertex that a reference curve projects, in world cm. None for any other source."""
    try:
        ref = curve.referencedEntity
        found = _SOURCE_KINDS.get(short_type(ref)) if ref is not None else None
        if found is None:
            return None
        kind, attr = found
        body = getattr(ref, "body", None)
        return {"kind": kind, "point": point(getattr(ref, attr)),
                "body": native_token(body) if body is not None else None, "token": ref.entityToken}
    except Exception:
        return None


def _end_points(c):
    """Sketch points of a curve with the suffix that names them in constraints and dimensions."""
    for attr, suffix in (("startSketchPoint", "start"), ("endSketchPoint", "end"), ("centerSketchPoint", "center")):
        p = getattr(c, attr, None)
        if p is not None:
            yield p, suffix


def _members(value):
    """The entities in a property value: one entity, a Fusion collection, or a sequence such as a SketchCurveVector."""
    if hasattr(value, "entityToken"):
        return [value]
    if hasattr(value, "item") and hasattr(value, "count"):
        return iterate(value)
    return list(value)


def _entities(obj, attrs, ids, errors, what):
    found = []
    for attr in attrs:
        try:
            value = getattr(obj, attr, None)
            if value is None:
                continue
            tokens = [e.entityToken for e in _members(value)]
        except Exception as exc:
            errors.append("%s %s: %s" % (what, attr, type(exc).__name__))
            continue
        found.extend(ids.get(t, t) for t in tokens)
    return found


_GENERIC_ATTRS = tuple(dict.fromkeys(
    [a for attrs in _CONSTRAINT_ATTRS.values() for a in attrs] + list(_DIMENSION_ATTRS) + ["entities"]))

_IDENTITY = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]


def _text_record(cid, t, errors):
    geometry = {
        "text": _try(errors, "%s text" % cid, lambda: t.text, ""),
        "height": _try(errors, "%s height" % cid, lambda: t.height, 0.0),
        "angle": _try(errors, "%s angle" % cid, lambda: t.angle, 0.0),
        "font": _try(errors, "%s font" % cid, lambda: t.fontName, ""),
    }
    position = _try(errors, "%s position" % cid, lambda: point(t.position))
    if position is not None:
        geometry["position"] = position
    return {"id": cid, "type": "SketchText", "construction": False, "reference": False, "geometry": geometry,
            "projected_from": None}


def _plane_record(sketch, errors):
    """The plane of the sketch. Fusion raises for a sketch on a body face unless the marker is before the sketch, so the
    record then names the face type only. The converter builds the plane from the transform."""
    try:
        plane = sketch.referencePlane
        return {"type": short_type(plane), "name": getattr(plane, "name", ""), "token": plane.entityToken}
    except Exception as exc:
        errors.append("plane: %s" % type(exc).__name__)
        return {"type": "BRepFace" if "BRefFace" in str(exc) or "BRepFace" in str(exc) else "Unknown", "name": ""}


def read_sketch(index, sketch):
    errors = []
    ids = {sketch.originPoint.entityToken: "origin"}
    curves = []
    for n, c in enumerate(iterate(sketch.sketchCurves)):
        cid = "c%d" % n
        ids[c.entityToken] = cid
        for p, suffix in _end_points(c):
            ids[p.entityToken] = "%s.%s" % (cid, suffix)
        curves.append(_curve_record(cid, c, errors))
    for t in iterate(sketch.sketchTexts):
        cid = "c%d" % len(curves)
        ids[t.entityToken] = cid
        curves.append(_text_record(cid, t, errors))
    points = []
    for p in iterate(sketch.sketchPoints):
        if p.entityToken not in ids:
            geometry = _try(errors, "point p%d" % len(points), lambda: point(p.geometry))
            if geometry is not None:
                ids[p.entityToken] = "p%d" % len(points)
                points.append({"id": "p%d" % len(points), "geometry": geometry})
    constraints = []
    for n, c in enumerate(iterate(sketch.geometricConstraints)):
        kind = short_type(c)
        attrs = _CONSTRAINT_ATTRS.get(kind, _GENERIC_ATTRS)
        constraints.append({"type": kind.replace("Constraint", ""),
                            "entities": _entities(c, attrs, ids, errors, "constraint %d" % n)})
    dimensions = []
    for n, d in enumerate(iterate(sketch.sketchDimensions)):
        record = _try(errors, "dimension %d" % n, lambda: {
            "type": short_type(d).replace("Sketch", "").replace("Dimension", ""),
            "entities": _entities(d, _DIMENSION_ATTRS, ids, errors, "dimension %d" % n),
            "expression": d.parameter.expression, "value": d.parameter.value})
        if record is not None:
            dimensions.append(record)
    record = {
        "index": index,
        "name": sketch.name,
        "plane": _plane_record(sketch, errors),
        "transform": _try(errors, "transform", lambda: matrix(sketch.transform), _IDENTITY),
        "curves": curves,
        "points": points,
        "constraints": constraints,
        "dimensions": dimensions,
    }
    if errors:
        record["read_errors"] = errors
    return record
