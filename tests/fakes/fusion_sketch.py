"""Fake Fusion sketches and their curves."""

from fusion import Coll, Matrix, Obj, P


SKETCH_COLLECTIONS = {"texts": "sketchTexts", "constraints": "geometricConstraints", "dimensions": "sketchDimensions"}


def sketch(name="Sketch1", curves=(), points=(), plane=None, **collections):
    """Sketch points are the end and center points of the curves, the origin and the given free points. `texts`,
    `constraints` and `dimensions` give the other collections of the sketch."""
    unknown = set(collections) - set(SKETCH_COLLECTIONS)
    if unknown:
        raise TypeError("unknown sketch collections: %s" % sorted(unknown))
    origin = Obj("SketchPoint", geometry=P(0, 0, 0))
    all_points = [origin]
    for c in curves:
        for attr in ("startSketchPoint", "endSketchPoint", "centerSketchPoint"):
            if hasattr(c, attr):
                all_points.append(getattr(c, attr))
    all_points.extend(points)
    entities = {attr: Coll(collections.get(key, ())) for key, attr in SKETCH_COLLECTIONS.items()}
    return Obj("Sketch", name=name, sketchCurves=Coll(curves), sketchPoints=Coll(all_points), originPoint=origin,
               referencePlane=plane if plane is not None else Obj("ConstructionPlane", name="XY"),
               transform=Matrix(1.0, 2.0, 3.0), **entities)


def curve(kind, geometry, ends=None, **attrs):
    """ends gives the sketch points of a curve whose geometry has no start and end point (an elliptical arc).
    `isConstruction`, `isReference` and `referencedEntity` default to False, False and None."""
    attrs = {"isConstruction": False, "isReference": False, "referencedEntity": None, **attrs}
    c = Obj(kind, geometry=geometry, **attrs)
    if ends is not None:
        c.startSketchPoint = Obj("SketchPoint", geometry=ends[0])
        c.endSketchPoint = Obj("SketchPoint", geometry=ends[1])
    for attr, source in (("startSketchPoint", "startPoint"), ("endSketchPoint", "endPoint"),
                         ("centerSketchPoint", "center")):
        if hasattr(geometry, source):
            setattr(c, attr, Obj("SketchPoint", geometry=getattr(geometry, source)))
    return c


def line(a, b, **kw):
    return curve("SketchLine", Obj("Line3D", startPoint=P(*a), endPoint=P(*b)), **kw)


def nurbs(degree, control_points, knots, weights=None, **attrs):
    """A NurbsCurve3D. getData returns (ok, points, degree, knots, isRational, weights, isPeriodic) as in Fusion.
    `isPeriodic` (default False) goes into that reply and `isClosed` (default False) is an attribute."""
    periodic = attrs.pop("isPeriodic", False)
    attrs = {"isClosed": False, **attrs}
    pts = [P(*p) for p in control_points]
    w = weights if weights is not None else [1.0] * len(pts)
    return Obj("NurbsCurve3D", getData=lambda: (True, pts, degree, tuple(knots), weights is not None, tuple(w), periodic),
               **attrs)


def profile(sketch_index=5, centroid=(2.0, 1.5, 0.0), area=3.0):
    sk = sketch("S")
    sk.timelineObject = Obj("TimelineObject", index=sketch_index)
    sk.sketchToModelSpace = lambda p: P(p.x + 100, p.y + 200, p.z + 300)
    return Obj("Profile", parentSketch=sk,
                  areaProperties=lambda: Obj("AreaProperties", centroid=P(*centroid), area=area))
