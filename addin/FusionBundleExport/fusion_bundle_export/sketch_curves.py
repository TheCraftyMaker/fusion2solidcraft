"""Records of the curves and texts of one sketch: geometry in sketch space and the source of a reference curve."""
from .common import native_token, point, short_type, try_read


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
        raise RuntimeError("NurbsCurve3D.getData failed")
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


def curve_record(cid, c, errors):
    kind = short_type(c)
    flags = {"construction": bool(c.isConstruction), "reference": bool(c.isReference)}
    geometry = try_read(errors, "%s geometry" % cid, lambda: _geometry(kind, c))
    if geometry is None:
        # A typed curve type with no geometry fails the schema, so the type name changes and the converter reports a loss.
        name = "Unreadable" + kind if kind in _TYPED_CURVES else kind
        return {"id": cid, "type": name, **flags, "geometry": _unsupported_geometry(), "projected_from": None}
    projected = try_read(errors, "%s projected_from" % cid, lambda: _source(c)) if c.isReference else None
    return {"id": cid, "type": kind, **flags, "geometry": geometry, "projected_from": projected}


_SOURCE_KINDS = {"BRepEdge": ("edge", "pointOnEdge"), "BRepFace": ("face", "pointOnFace"),
                 "BRepVertex": ("vertex", "geometry")}


def _source(curve):
    """The picked edge, face or vertex that a reference curve projects, in world cm. None for any other source."""
    ref = curve.referencedEntity
    found = _SOURCE_KINDS.get(short_type(ref)) if ref is not None else None
    if found is None:
        return None
    kind, attr = found
    body = getattr(ref, "body", None)
    return {"kind": kind, "point": point(getattr(ref, attr)),
            "body": native_token(body) if body is not None else None, "token": ref.entityToken}


def end_points(c):
    """Sketch points of a curve with the suffix that names them in constraints and dimensions."""
    for attr, suffix in (("startSketchPoint", "start"), ("endSketchPoint", "end"), ("centerSketchPoint", "center")):
        p = getattr(c, attr, None)
        if p is not None:
            yield p, suffix


def text_record(cid, t, errors):
    geometry = {
        "text": try_read(errors, "%s text" % cid, lambda: t.text, ""),
        "height": try_read(errors, "%s height" % cid, lambda: t.height, 0.0),
        "angle": try_read(errors, "%s angle" % cid, lambda: t.angle, 0.0),
        "font": try_read(errors, "%s font" % cid, lambda: t.fontName, ""),
    }
    position = try_read(errors, "%s position" % cid, lambda: point(t.position))
    if position is not None:
        geometry["position"] = position
    return {"id": cid, "type": "SketchText", "construction": False, "reference": False, "geometry": geometry,
            "projected_from": None}
