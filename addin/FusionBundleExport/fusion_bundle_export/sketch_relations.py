"""Records of the constraints and dimensions of one sketch, with the ids of the entities that they relate."""
from .common import READ_ERRORS, iterate, short_type, try_read
from .export_picks import PICK_ERRORS, pick_reader

# Entity attributes of each constraint and dimension class, in Fusion API names.
_CONSTRAINT_ATTRS = {
    "SymmetryConstraint": ("entityOne", "entityTwo", "symmetryLine"),
    "CoincidentConstraint": ("point", "entity"),
    "PerpendicularConstraint": ("lineOne", "lineTwo"),
    "ParallelConstraint": ("lineOne", "lineTwo"),
    "CollinearConstraint": ("lineOne", "lineTwo"),
    "HorizontalConstraint": ("line",),
    "VerticalConstraint": ("line",),
    "HorizontalPointsConstraint": ("pointOne", "pointTwo"),
    "VerticalPointsConstraint": ("pointOne", "pointTwo"),
    "MidPointConstraint": ("point", "midPointCurve"),
    "TangentConstraint": ("curveOne", "curveTwo"),
    "ConcentricConstraint": ("entityOne", "entityTwo"),
    "OffsetConstraint": ("parentCurves", "childCurves"),
    "EqualConstraint": ("curveOne", "curveTwo"),
    "FixConstraint": ("entity",),
    "SmoothConstraint": ("curveOne", "curveTwo"),
    "PolygonConstraint": ("points",),
    "CircularPatternConstraint": ("entities",),
    "RectangularPatternConstraint": ("entities",),
    "CoincidentToSurfaceConstraint": ("point",),
    "PerpendicularToSurfaceConstraint": ("curve",),
    "LineOnPlanarSurfaceConstraint": ("line",),
    "LineParallelToPlanarSurfaceConstraint": ("line",),
}
_DIMENSION_ATTRS = {
    "SketchLinearDiameterDimension": ("line", "entityTwo"),
    "SketchTangentDistanceDimension": ("entityOne", "circleOrArc"),
    "SketchDistanceBetweenPointAndSurfaceDimension": ("point",),
    "SketchDistanceBetweenLineAndPlanarSurfaceDimension": ("line",),
}
_OTHER_DIMENSION_ATTRS = (
    "entityOne", "entityTwo", "entity", "line", "lineOne", "lineTwo", "circleOne", "circleTwo", "ellipse",
    "arc", "circle", "parentCurves", "childCurves",
)
_GENERIC_ATTRS = tuple(dict.fromkeys(
    [a for attrs in _CONSTRAINT_ATTRS.values() for a in attrs] + list(_OTHER_DIMENSION_ATTRS)))

_SURFACE_ATTRS = ("surface", "planarSurface")
_ORIENTATIONS = ("aligned", "horizontal", "vertical")  # DimensionOrientations 0 to 2
_DISTANCE_TYPES = ("extent", "spacing")  # PatternDistanceType 0 and 1


def _members(value):
    """The entities in a property value: one entity, a Fusion collection, or a sequence such as a SketchCurveVector."""
    if hasattr(value, "entityToken"):
        return [value]
    if hasattr(value, "item") and hasattr(value, "count"):
        return iterate(value)
    return list(value)


def entity_ids(obj, attrs, ids, errors, what):
    """The ids of the entities in the properties `attrs` of obj. An entity that is not in the sketch gives its token."""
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


def _parameter(param):
    return {"expression": param.expression, "value": param.value}


def _direction(con, suffix, ids, errors, what):
    """One direction of a rectangular pattern. entity is None for the default direction."""
    line = entity_ids(con, ("direction%sEntity" % suffix,), ids, errors, what)
    return {"entity": line[0] if line else None, "quantity": _parameter(getattr(con, "quantity" + suffix)),
            "distance": _parameter(getattr(con, "distance" + suffix)),
            "symmetric": bool(getattr(con, "isSymmetricInDirection" + suffix))}


def _pattern(kind, con, ids, errors, what):
    """The settings of a pattern constraint, or None for another constraint."""
    if kind not in ("RectangularPatternConstraint", "CircularPatternConstraint"):
        return None
    record = {"created": entity_ids(con, ("createdEntities",), ids, errors, what),
              "suppressed": [bool(s) for s in con.isSuppressed]}
    if kind == "CircularPatternConstraint":
        center = entity_ids(con, ("centerPoint",), ids, errors, what)
        record.update(center=center[0] if center else None, quantity=_parameter(con.quantity), angle=_parameter(con.totalAngle),
                      symmetric=bool(con.isSymmetric))
    else:
        record.update(directions=[_direction(con, s, ids, errors, what) for s in ("One", "Two")],
                      distance_type=_DISTANCE_TYPES[con.distanceType])
    return record


def _surface(obj, errors, what):
    """The face or plane that a constraint or dimension refers to, as a pick, or None when it has none."""
    for attr in _SURFACE_ATTRS:
        try:
            surface = getattr(obj, attr, None)
            reader = pick_reader(short_type(surface)) if surface is not None else None
            if reader is not None:
                return reader(surface)
        except PICK_ERRORS as exc:
            errors.append("%s %s: %s" % (what, attr, type(exc).__name__))
    return None


def _with(record, **extras):
    """The record with the extras that have a value."""
    record.update((k, v) for k, v in extras.items() if v is not None)
    return record


def read_constraints(sketch, ids, errors):
    constraints = []
    for n, c in enumerate(iterate(sketch.geometricConstraints)):
        kind, what = short_type(c), "constraint %d" % n
        record = {"type": kind.replace("Constraint", ""),
                  "entities": entity_ids(c, _CONSTRAINT_ATTRS.get(kind, _GENERIC_ATTRS), ids, errors, what)}
        pattern = try_read(errors, what + " pattern", lambda: _pattern(kind, c, ids, errors, what))
        constraints.append(_with(record, pattern=pattern, surface=_surface(c, errors, what)))
    return constraints


def _dimension(d, ids, errors, what):
    kind, param = short_type(d), d.parameter
    record = {"type": kind.replace("Sketch", "").replace("Dimension", ""),
              "entities": entity_ids(d, _DIMENSION_ATTRS.get(kind, _OTHER_DIMENSION_ATTRS), ids, errors, what),
              "expression": param.expression if param is not None else "",
              "value": param.value if param is not None else d.value}
    orientation = getattr(d, "orientation", None)
    return _with(record, orientation=None if orientation is None else _ORIENTATIONS[orientation],
                 driven=None if getattr(d, "isDriving", True) else True, surface=_surface(d, errors, what))


def read_dimensions(sketch, ids, errors):
    dimensions = []
    for n, d in enumerate(iterate(sketch.sketchDimensions)):
        what = "dimension %d" % n
        record = try_read(errors, what, lambda: _dimension(d, ids, errors, what))
        if record is not None:
            dimensions.append(record)
    return dimensions
