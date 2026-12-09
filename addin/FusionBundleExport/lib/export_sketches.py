"""One sketches/<index>.json per sketch: curves, points, constraints and dimensions in sketch space."""
from .common import iterate, matrix, point, short_type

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
    return {"degree": g.degree, "control_points": [point(p) for p in g.controlPoints], "knots": list(g.knots),
            "weights": list(g.weights) if g.isRational else None, "periodic": bool(g.isPeriodic),
            "closed": bool(g.isClosed)}


def _geometry(kind, g):
    if kind == "SketchLine":
        return {"start": point(g.startPoint), "end": point(g.endPoint)}
    if kind == "SketchArc":
        return _arc_fields(g)
    if kind == "SketchCircle":
        return {"center": point(g.center), "normal": point(g.normal), "radius": g.radius}
    if kind == "SketchEllipse":
        return _ellipse_fields(g)
    if kind == "SketchEllipticalArc":
        fields = _ellipse_fields(g)
        fields.update(start_angle=g.startAngle, end_angle=g.endAngle, start=point(g.startPoint),
                      end=point(g.endPoint))
        return fields
    return _nurbs_fields(g)


def _source(curve):
    ref = curve.referencedEntity
    if ref is None:
        return None
    source = {"type": short_type(ref), "token": ref.entityToken}
    for attr, key in (("pointOnEdge", "point"), ("pointOnFace", "point")):
        if hasattr(ref, attr):
            source[key] = point(getattr(ref, attr))
    body = getattr(ref, "body", None)
    if body is not None:
        native = getattr(body, "nativeObject", None) or body
        source["body"] = native.entityToken
        source["body_name"] = native.name
    return source


def _entities(obj, attrs, ids):
    found = []
    for attr in attrs:
        value = getattr(obj, attr, None)
        if value is None:
            continue
        for e in (iterate(value) if hasattr(value, "count") or isinstance(value, (list, tuple)) else [value]):
            found.append(ids.get(e.entityToken, e.entityToken))
    return found


def read_sketch(index, sketch):
    ids = {}
    curves = []
    for n, c in enumerate(iterate(sketch.sketchCurves)):
        ids[c.entityToken] = "c%d" % n
        kind = short_type(c)
        curves.append({"id": "c%d" % n, "type": kind, "construction": bool(c.isConstruction),
                       "reference": bool(c.isReference), "geometry": _geometry(kind, c.geometry),
                       "projected_from": _source(c) if c.isReference else None})
    for n, t in enumerate(iterate(sketch.sketchTexts)):
        cid = "c%d" % len(curves)
        ids[t.entityToken] = cid
        curves.append({"id": cid, "type": "SketchText", "construction": False, "reference": False,
                       "geometry": {"text": t.text, "height": t.height, "angle": t.angle, "font": t.fontName,
                                    "position": point(t.position)},
                       "projected_from": None})
    points = []
    for n, p in enumerate(iterate(sketch.sketchPoints)):
        ids[p.entityToken] = "p%d" % n
        points.append({"id": "p%d" % n, "geometry": point(p.geometry)})
    constraints = []
    for c in iterate(sketch.geometricConstraints):
        kind = short_type(c)
        constraints.append({"type": kind.replace("Constraint", ""),
                            "entities": _entities(c, _CONSTRAINT_ATTRS.get(kind, ()), ids)})
    dimensions = []
    for d in iterate(sketch.sketchDimensions):
        dimensions.append({"type": short_type(d).replace("Sketch", "").replace("Dimension", ""),
                           "entities": _entities(d, _DIMENSION_ATTRS, ids),
                           "expression": d.parameter.expression, "value": d.parameter.value})
    plane = sketch.referencePlane
    return {
        "index": index,
        "name": sketch.name,
        "plane": {"type": short_type(plane), "name": getattr(plane, "name", ""), "token": plane.entityToken},
        "transform": matrix(sketch.transform),
        "curves": curves,
        "points": points,
        "constraints": constraints,
        "dimensions": dimensions,
    }
