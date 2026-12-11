"""One sketches/<index>.json per sketch: curves, points, constraints and dimensions in sketch space."""
from .common import READ_ERRORS, iterate, matrix, point, short_type, try_read
from .sketch_curves import curve_record, end_points, text_record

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
        except READ_ERRORS as exc:
            errors.append("%s %s: %s" % (what, attr, type(exc).__name__))
            continue
        found.extend(ids.get(t, t) for t in tokens)
    return found


_GENERIC_ATTRS = tuple(dict.fromkeys(
    [a for attrs in _CONSTRAINT_ATTRS.values() for a in attrs] + list(_DIMENSION_ATTRS) + ["entities"]))

_IDENTITY = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]


def _plane_record(sketch, errors):
    """The plane of the sketch. Fusion raises for a sketch on a body face unless the marker is before the sketch, so the
    record then names the face type only. The converter builds the plane from the transform."""
    try:
        plane = sketch.referencePlane
        return {"type": short_type(plane), "name": getattr(plane, "name", ""), "token": plane.entityToken}
    except READ_ERRORS as exc:
        errors.append("plane: %s" % type(exc).__name__)
        return {"type": "BRepFace" if "BRefFace" in str(exc) or "BRepFace" in str(exc) else "Unknown", "name": ""}


def _read_curves(sketch, ids, errors):
    """Curve and text records. ids gets the id of each curve, its sketch points and each text."""
    curves = []
    for n, c in enumerate(iterate(sketch.sketchCurves)):
        cid = "c%d" % n
        ids[c.entityToken] = cid
        for p, suffix in end_points(c):
            ids[p.entityToken] = "%s.%s" % (cid, suffix)
        curves.append(curve_record(cid, c, errors))
    for t in iterate(sketch.sketchTexts):
        cid = "c%d" % len(curves)
        ids[t.entityToken] = cid
        curves.append(text_record(cid, t, errors))
    return curves


def _read_points(sketch, ids, errors):
    """Records of the sketch points that no curve owns."""
    points = []
    for p in iterate(sketch.sketchPoints):
        if p.entityToken not in ids:
            geometry = try_read(errors, "point p%d" % len(points), lambda: point(p.geometry))
            if geometry is not None:
                ids[p.entityToken] = "p%d" % len(points)
                points.append({"id": "p%d" % len(points), "geometry": geometry})
    return points


def _read_constraints(sketch, ids, errors):
    constraints = []
    for n, c in enumerate(iterate(sketch.geometricConstraints)):
        kind = short_type(c)
        attrs = _CONSTRAINT_ATTRS.get(kind, _GENERIC_ATTRS)
        constraints.append({"type": kind.replace("Constraint", ""),
                            "entities": _entities(c, attrs, ids, errors, "constraint %d" % n)})
    return constraints


def _read_dimensions(sketch, ids, errors):
    dimensions = []
    for n, d in enumerate(iterate(sketch.sketchDimensions)):
        record = try_read(errors, "dimension %d" % n, lambda: {
            "type": short_type(d).replace("Sketch", "").replace("Dimension", ""),
            "entities": _entities(d, _DIMENSION_ATTRS, ids, errors, "dimension %d" % n),
            "expression": d.parameter.expression, "value": d.parameter.value})
        if record is not None:
            dimensions.append(record)
    return dimensions


def read_sketch(index, sketch):
    errors = []
    ids = {sketch.originPoint.entityToken: "origin"}
    curves = _read_curves(sketch, ids, errors)
    points = _read_points(sketch, ids, errors)
    constraints = _read_constraints(sketch, ids, errors)
    dimensions = _read_dimensions(sketch, ids, errors)
    record = {
        "index": index,
        "name": sketch.name,
        "plane": _plane_record(sketch, errors),
        "transform": try_read(errors, "transform", lambda: matrix(sketch.transform), _IDENTITY),
        "curves": curves,
        "points": points,
        "constraints": constraints,
        "dimensions": dimensions,
    }
    if errors:
        record["read_errors"] = errors
    return record
