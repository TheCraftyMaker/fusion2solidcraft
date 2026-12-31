"""One sketches/<index>.json per sketch: curves, points, constraints and dimensions in sketch space."""
from .common import READ_ERRORS, iterate, matrix, point, short_type, try_read
from .sketch_curves import curve_record, end_points, text_record
from .sketch_relations import read_constraints, read_dimensions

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
    """Curve and text records, and the groups of curve ends that are one sketch point. ids gets the id of each curve, its
    sketch points and each text."""
    curves, owners = [], {}
    for n, c in enumerate(iterate(sketch.sketchCurves)):
        cid = "c%d" % n
        ids[c.entityToken] = cid
        for p, suffix in end_points(c):
            ids[p.entityToken] = "%s.%s" % (cid, suffix)
            owners.setdefault(p.entityToken, []).append(ids[p.entityToken])
        curves.append(curve_record(cid, c, errors))
    for t in iterate(sketch.sketchTexts):
        cid = "c%d" % len(curves)
        ids[t.entityToken] = cid
        curves.append(text_record(cid, t, ids, errors))
    return curves, [names for names in owners.values() if len(names) > 1]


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


def read_sketch(index, sketch):
    errors = []
    ids = {sketch.originPoint.entityToken: "origin"}
    curves, joined = _read_curves(sketch, ids, errors)
    points = _read_points(sketch, ids, errors)
    constraints = read_constraints(sketch, ids, errors)
    dimensions = read_dimensions(sketch, ids, errors)
    record = {
        "index": index,
        "name": sketch.name,
        "plane": _plane_record(sketch, errors),
        "transform": try_read(errors, "transform", lambda: matrix(sketch.transform), _IDENTITY),
        "curves": curves,
        "points": points,
        "joined": joined,
        "constraints": constraints,
        "dimensions": dimensions,
    }
    if errors:
        record["read_errors"] = errors
    return record
