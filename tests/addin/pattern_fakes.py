"""Fake Fusion pattern and mirror features for the reader and schema tests."""
import fusion as fx
import fusion_sketch as fs
from feature_support import check_schema
from fusion_bundle_export.export_features import read_feature

INPUT = ("inputEntities", "inputs")


def mp(name, expression, value):
    return fx.Obj("ModelParameter", name=name, expression=expression, value=value)


def elements(*shifts, suppressed=()):
    return fx.Coll([fx.Obj("PatternElement", id=n, isSuppressed=n in suppressed, transform=fx.Matrix(*shift))
                    for n, shift in enumerate(shifts)])


def extrude_feature(name="Extrude1", index=2):
    return fx.Obj("ExtrudeFeature", name=name, timelineObject=fx.Obj("TimelineObject", index=index))


def common(**over):
    attrs = dict(patternEntityType=1, patternComputeOption=0, patternElements=elements((0, 0, 0), (3, 0, 0)),
                 inputEntities=fx.Coll([extrude_feature()]))
    attrs.update(over)
    return attrs


def rectangular(**over):
    attrs = common(quantityOne=mp("d4", "2", 2), quantityTwo=mp("d5", "1", 1), distanceOne=mp("d6", "3 cm", 3.0),
                   distanceTwo=mp("d7", "0 mm", 0.0), directionOne=fx.P(1, 0, 0), directionTwo=fx.P(0, 1, 0),
                   isSymmetricInDirectionOne=False, isSymmetricInDirectionTwo=True, patternDistanceType=1,
                   directionOneEntity=fx.Obj("ConstructionAxis", name="X Axis"), directionTwoEntity=None)
    attrs.update(over)
    return fx.Obj("RectangularPatternFeature", **attrs)


def circular(**over):
    axis = fx.Obj("ConstructionAxis", name="Z Axis",
                  geometry=fx.Obj("InfiniteLine3D", origin=fx.P(1, 2, 3), direction=fx.P(0, 0, 1)))
    attrs = common(quantity=mp("d1", "4", 4), totalAngle=mp("d2", "360 deg", 6.283185307179586), isSymmetric=False, axis=axis)
    attrs.update(over)
    return fx.Obj("CircularPatternFeature", **attrs)


def sketch_curve_entity(index=1):
    line = fs.line((0, 0, 0), (2, 0, 0))
    sk = fs.sketch("S", curves=[line])
    sk.timelineObject = fx.Obj("TimelineObject", index=index)
    line.parentSketch = sk
    line.worldGeometry = fx.Obj("Line3D", startPoint=fx.P(0, 0, 0), endPoint=fx.P(2, 0, 0), evaluator=fx.Obj(
        "CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 2.0),
        getPointAtParameter=lambda t: (True, fx.P(t, 0.0, 0.0))))
    return fx.Obj("PathEntity", entity=line, curve=line.worldGeometry, isOpposedToEntity=True)


def path_pattern(**over):
    attrs = common(quantity=mp("d1", "3", 3), distance=mp("d2", "10 cm", 10.0), startPoint=0.25, isFlipDirection=True,
                   isOrientationAlongPath=True, isSymmetric=False, patternDistanceType=0,
                   path=fx.Coll([sketch_curve_entity()]))
    attrs.update(over)
    return fx.Obj("PathPatternFeature", **attrs)


def mirror(**over):
    plane = fx.Obj("ConstructionPlane", name="XY Plane", entityToken="plane1",
                   geometry=fx.Obj("Plane", origin=fx.P(0, 0, 1), normal=fx.P(0, 0, 1)))
    attrs = dict(inputEntities=fx.Coll([fx.body("B")]), mirrorPlane=plane, isCombine=True,
                 patternComputeOption=1, patternElements=elements((0, 0, 0), (0, 0, 2)))
    attrs.update(over)
    return fx.Obj("MirrorFeature", **attrs)


def record(kind, entity):
    rec = read_feature(5, kind + "1", kind, entity)
    check_schema(rec)
    return rec
