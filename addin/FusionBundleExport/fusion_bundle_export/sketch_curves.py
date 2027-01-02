"""Records of the curves and texts of one sketch: geometry in sketch space and the source of a reference curve."""
from .common import iterate, native_token, point, short_type, try_read
from .export_picks import PICK_ERRORS, pick_reader
from .sketch_relations import entity_ids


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
    fields = _nurbs_fields(g)
    if kind == "SketchFittedSpline":
        fields["fit_points"] = [point(p.geometry) for p in iterate(getattr(c, "fitPoints", None))]
    if kind == "SketchConicCurve":
        fields.update(apex=point(c.apexSketchPoint.geometry), rho=c.rhoValue)
    return fields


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
    for attr, suffix in (("startSketchPoint", "start"), ("endSketchPoint", "end"), ("centerSketchPoint", "center"),
                         ("apexSketchPoint", "apex")):
        p = getattr(c, attr, None)
        if p is not None:
            yield p, suffix


_TEXT_KINDS = {"MultiLineTextDefinition": "box", "AlongPathTextDefinition": "along_path", "FitOnPathTextDefintion": "fit_on_path",
               "FitOnPathTextDefinition": "fit_on_path"}


def _path(entity, ids):
    """The id of the sketch curve that a text follows, or a pick for an edge of a body."""
    if entity.entityToken in ids:
        return ids[entity.entityToken]
    reader = pick_reader(short_type(entity))
    try:
        return reader(entity) if reader is not None else None
    except PICK_ERRORS:
        return None


def _text_layout(definition, ids, errors, cid):
    """How a text is placed: in a box, along a path or spread over a path. box lists the ids of the four box lines."""
    kind = _TEXT_KINDS.get(short_type(definition))
    if kind is None:
        return None
    layout = {"kind": kind}
    if kind == "box":
        layout["box"] = entity_ids(definition, ("rectangleLines",), ids, errors, cid)
        layout["vertical"] = definition.verticalAlignment
    else:
        layout.update(path=_path(definition.path, ids), above=bool(definition.isAbovePath))
    if kind != "fit_on_path":
        layout.update(horizontal=definition.horizontalAlignment, spacing=definition.characterSpacing)
    return layout


def _ink(text):
    """The box [x min, y min, x max, y max] around the ends of the curves that outline the letters."""
    # Fusion gives no outline for a text whose extrude is the last feature, until the bounding box of the text is read.
    getattr(text, "boundingBox", None)
    ends = []
    for curve in text.asCurves():
        evaluator = curve.evaluator
        _, start, end = evaluator.getParameterExtents()
        ends += [evaluator.getPointAtParameter(t)[1] for t in (start, end)]
    if not ends:
        return None
    xs, ys = [p.x for p in ends], [p.y for p in ends]
    return [min(xs), min(ys), max(xs), max(ys)]


def text_record(cid, t, ids, errors):
    geometry = {
        "text": try_read(errors, "%s text" % cid, lambda: t.text, ""),
        "height": try_read(errors, "%s height" % cid, lambda: t.height, 0.0),
        "angle": try_read(errors, "%s angle" % cid, lambda: t.angle, 0.0),
        "font": try_read(errors, "%s font" % cid, lambda: t.fontName, ""),
    }
    optional = {
        "position": lambda: point(t.position),
        "style": lambda: getattr(t, "textStyle", None),
        "flip": lambda: [bool(t.isHorizontalFlip), bool(t.isVerticalFlip)] if hasattr(t, "isVerticalFlip") else None,
        "layout": lambda: _text_layout(t.definition, ids, errors, cid) if hasattr(t, "definition") else None,
        "ink": lambda: _ink(t) if hasattr(t, "asCurves") else None,
    }
    for name, read in optional.items():
        value = try_read(errors, "%s %s" % (cid, name), read)
        if value is not None:
            geometry[name] = value
    return {"id": cid, "type": "SketchText", "construction": False, "reference": False, "geometry": geometry,
            "projected_from": None}
