"""Rib, Web and Plastic Boss: the property records and the picks."""
import fusion as fx
import pytest

import fusion_sketch as fs
from feature_support import check_schema
from fusion_bundle_export.export_features import read_feature


def param(text, value, role):
    return fx.Obj("ModelParameter", expression=text, value=value, role=role)


def world_line(start, end):
    """A sketch line with the world geometry that its pick reads."""
    line = fs.line(start, end)
    line.worldGeometry = fx.Obj("Line3D", evaluator=fx.Obj(
        "CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 1.0),
        getPointAtParameter=lambda t: (True, fx.P(*(a + t * (b - a) for a, b in zip(start, end))))))
    return line


def curves():
    """Two joined lines of the sketch at timeline index 5."""
    found = [world_line((0, 0, 0), (1, 0, 0)), world_line((1, 0, 0), (2, 1, 0))]
    owner = fs.sketch(curves=found)
    owner.timelineObject = fx.Obj("TimelineObject", index=5)
    for curve in found:
        curve.parentSketch = owner
    return found


def attributes(**over):
    attrs = dict(curves=curves(), thickness=param("t", 0.3, "Thickness"), isSymmetric=True, isFlipped=False,
                 isThicknessFromTop=False, extentType=0, depth=None, draftAngle=None, filletRadius=None)
    attrs.update(over)
    return attrs


def rib(**over):
    return fx.Obj("RibFeature", **dict(attributes(draftPullDirection=None, isDraftDirectionFlipped=False), **over))


def web(**over):
    return fx.Obj("WebFeature", **dict(attributes(isExtended=True), **over))


@pytest.mark.parametrize("kind, feature, own", [("Rib", rib, {"is_draft_direction_flipped": False}),
                                                ("Web", web, {"is_extended": True})])
def test_record_of_a_rib_or_web_to_the_next_face(kind, feature, own):
    rec = read_feature(6, kind + "1", kind, feature())
    check_schema(rec)
    assert rec["properties"] == {
        "thickness": {"expression": "t", "value": 0.3, "role": "Thickness"}, "is_symmetric": True, "is_flipped": False,
        "is_thickness_from_top": False, "extent_type": "ToNext", "depth": None, "draft_angle": None,
        "fillet_radius": None, **own}
    assert [(p["kind"], p["role"], p["sketch_index"], p["curve_id"]) for p in rec["picks"]] == [
        ("sketch_curve", "curve", 5, "c0"), ("sketch_curve", "curve", 5, "c1")]


def test_the_depth_and_the_draft_of_a_rib_are_recorded():
    plane = fx.Obj("ConstructionPlane", name="XY", geometry=fx.Obj("Plane", origin=fx.P(0, 0, 0), normal=fx.P(0, 0, 1)))
    rec = read_feature(6, "Rib1", "Rib", rib(extentType=1, depth=param("5 mm", 0.5, "Depth"), draftPullDirection=plane,
                                             draftAngle=param("2 deg", 0.0349, "Draft")))
    check_schema(rec)
    assert rec["properties"]["extent_type"] == "Distance" and rec["properties"]["depth"]["value"] == 0.5
    assert rec["properties"]["draft_angle"]["expression"] == "2 deg"
    assert (rec["picks"][-1]["kind"], rec["picks"][-1]["role"]) == ("plane", "pull")


def boss(**over):
    placed = fx.Obj("SketchPoint", worldGeometry=fx.P(2, 1.5, 1.4),
                    parentSketch=fx.Obj("Sketch", timelineObject=fx.Obj("TimelineObject", index=3)))
    attrs = dict(shapeType=1, alignmentType=0, holeType=0, holeExtentType=2, ribType=0, direction=fx.P(0, 0, 1),
                 isDirectionFlipped=False, isGeometryOpposite=True, diameter=param("od", 0.8, "Diameter"),
                 positionDefinition=fx.Obj("SketchPointsBossPositionDefinition", sketchPoints=fx.Coll([placed])))
    attrs.update(over)
    return fx.Obj("BossFeature", **attrs)


def test_boss_record():
    rec = read_feature(4, "Boss1", "Boss", boss())
    check_schema(rec)
    p = rec["properties"]
    assert (p["shape"], p["alignment"], p["hole_type"], p["hole_extent"], p["rib_type"]) == (
        "ConstantDiameter", "Flat", "Simple", "BlindDepth", "None")
    assert p["direction"] == [0, 0, 1] and p["is_geometry_opposite"] is True
    assert p["sketch_points"] == [{"sketch_index": 3, "point_cm": [2, 1.5, 1.4]}]
    assert p["sizes"]["diameter"] == {"expression": "od", "value": 0.8, "role": "Diameter"}
