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


def _unsupported_geometry():
    """An empty periodic NURBS record. The converter finds no usable control points and reports the curve as not supported."""
    return {"degree": 0, "control_points": [], "knots": [], "weights": None, "periodic": True, "closed": False}


def _curve_record(cid, c):
    kind = short_type(c)
    try:
        geometry = _geometry(kind, c.geometry)
    except Exception:
        return {"id": cid, "type": kind, "construction": bool(c.isConstruction), "reference": bool(c.isReference),
                "geometry": _unsupported_geometry(), "projected_from": None}
    return {"id": cid, "type": kind, "construction": bool(c.isConstruction), "reference": bool(c.isReference),
            "geometry": geometry, "projected_from": _source(c) if c.isReference else None}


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


def _entities(obj, attrs, ids):
    found = []
    for attr in attrs:
        value = getattr(obj, attr, None)
        if value is None:
            continue
        for e in (iterate(value) if hasattr(value, "count") or isinstance(value, (list, tuple)) else [value]):
            found.append(ids.get(e.entityToken, e.entityToken))
    return found


_GENERIC_ATTRS = tuple(dict.fromkeys(
    [a for attrs in _CONSTRAINT_ATTRS.values() for a in attrs] + list(_DIMENSION_ATTRS) + ["entities"]))


def read_sketch(index, sketch):
    ids = {sketch.originPoint.entityToken: "origin"}
    curves = []
    for n, c in enumerate(iterate(sketch.sketchCurves)):
        cid = "c%d" % n
        ids[c.entityToken] = cid
        for p, suffix in _end_points(c):
            ids[p.entityToken] = "%s.%s" % (cid, suffix)
        curves.append(_curve_record(cid, c))
    for t in iterate(sketch.sketchTexts):
        cid = "c%d" % len(curves)
        ids[t.entityToken] = cid
        curves.append({"id": cid, "type": "SketchText", "construction": False, "reference": False,
                       "geometry": {"text": t.text, "height": t.height, "angle": t.angle, "font": t.fontName,
                                    "position": point(t.position)},
                       "projected_from": None})
    points = []
    for p in iterate(sketch.sketchPoints):
        if p.entityToken not in ids:
            ids[p.entityToken] = "p%d" % len(points)
            points.append({"id": "p%d" % len(points), "geometry": point(p.geometry)})
    constraints = []
    for c in iterate(sketch.geometricConstraints):
        kind = short_type(c)
        attrs = _CONSTRAINT_ATTRS.get(kind, _GENERIC_ATTRS)
        constraints.append({"type": kind.replace("Constraint", ""), "entities": _entities(c, attrs, ids)})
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
