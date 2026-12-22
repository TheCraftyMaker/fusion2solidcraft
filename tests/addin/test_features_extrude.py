"""Extrude options: extents to and from an entity, the thin wall location and an open profile."""
import pytest

import fusion as fx

from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema, full_extrude, param


def _planar_face(normal, point=(0.0, 0.0, 1.0), surface="Plane"):
    face = fx.face(fx.body(), point=point, surface=surface)
    face.evaluator = fx.Obj("SurfaceEvaluator", getNormalAtPoint=lambda p: (True, fx.P(*normal)))
    return face


def _plane():
    geometry = fx.Obj("Plane", origin=fx.P(0.0, 0.0, 2.0), normal=fx.P(0.0, 0.0, 1.0))
    return fx.Obj("ConstructionPlane", name="Stop", geometry=geometry)


def _to(entity, offset="0 mm", value=0.0, chained=False, minimum=True):
    return fx.Obj("ToEntityExtentDefinition", entity=entity, offset=param(offset, value), isChained=chained,
                  isMinimumSolution=minimum)


def _read(**over):
    over.setdefault("isThinExtrude", False)
    rec = read_feature(3, "Extrude1", "Extrude", full_extrude(**over))
    check_schema(rec)
    assert "read_errors" not in rec["properties"], rec["properties"]["read_errors"]
    return rec


def _picks(rec, role):
    return [p for p in rec["picks"] if p.get("role") == role]


def test_a_one_sided_to_face_extent_comes_from_extent_one():
    """Fusion gives the retired OneSideToExtentDefinition as extentDefinition, and it names no offset."""
    face = _planar_face((0.0, 0.0, -1.0))
    rec = _read(extentType=0, extentDefinition=fx.Obj("OneSideToExtentDefinition"),
                extentOne=_to(face, "2 mm", 0.2))
    assert rec["properties"]["extent_one"] == {
        "type": "ToEntityExtentDefinition", "offset": {"expression": "2 mm", "value": 0.2}, "is_chained": False,
        "is_minimum_solution": True, "entity_normal": [0.0, 0.0, -1.0], "entity_point_cm": [0.0, 0.0, 1.0]}
    assert _picks(rec, "to")[0]["kind"] == "face"


def test_a_to_plane_extent_records_the_plane_normal():
    rec = _read(extentType=0, extentOne=_to(_plane()))
    one = rec["properties"]["extent_one"]
    assert (one["entity_normal"], one["entity_point_cm"]) == ([0.0, 0.0, 1.0], [0.0, 0.0, 2.0])
    assert _picks(rec, "to")[0]["kind"] == "plane"


def test_a_curved_target_face_records_no_normal():
    rec = _read(extentType=0, extentOne=_to(_planar_face((1.0, 0.0, 0.0), surface="Cylinder")))
    assert "entity_normal" not in rec["properties"]["extent_one"]


def test_the_second_side_picks_its_own_target():
    near, far = _planar_face((0.0, 0.0, 1.0)), _plane()
    rec = _read(extentType=1, hasTwoExtents=True, extentOne=_to(near), extentTwo=_to(far),
                taperAngleOne=param("0 deg", 0.0), taperAngleTwo=param("0 deg", 0.0))
    assert [p["kind"] for p in _picks(rec, "to")] == ["face"]
    assert [p["kind"] for p in _picks(rec, "to2")] == ["plane"]
    assert rec["properties"]["extent_two"]["type"] == "ToEntityExtentDefinition"


def test_a_from_entity_start_records_offset_normal_and_pick():
    face = _planar_face((0.0, 0.0, -1.0))
    start = fx.Obj("FromEntityStartDefinition", entity=face, offset=param("1 mm", 0.1))
    rec = _read(startExtent=start)
    assert rec["properties"]["start_extent"] == {
        "type": "FromEntityStartDefinition", "offset": {"expression": "1 mm", "value": 0.1},
        "entity_normal": [0.0, 0.0, -1.0], "entity_point_cm": [0.0, 0.0, 1.0]}
    assert _picks(rec, "from")[0]["kind"] == "face"


@pytest.mark.parametrize("value, name", [(0, "Side1"), (1, "Center"), (2, "Side2")])
def test_a_thin_extrude_records_the_wall_location(value, name):
    rec = _read(isThinExtrude=True, thinExtrudeWallLocationOne=value)
    assert rec["properties"]["thin_wall_location_one"] == name
    assert "thin_wall_location_two" not in rec["properties"]


def test_a_two_sided_thin_extrude_records_both_locations():
    rec = _read(isThinExtrude=True, hasTwoExtents=True, extentType=1, thinExtrudeWallLocationOne=0,
                thinExtrudeWallLocationTwo=2, thinExtrudeWallThicknessTwo=param("1 mm", 0.1),
                taperAngleOne=param("0 deg", 0.0), taperAngleTwo=param("0 deg", 0.0),
                extentOne=fx.Obj("DistanceExtentDefinition", distance=param("5 mm", 0.5)),
                extentTwo=fx.Obj("DistanceExtentDefinition", distance=param("5 mm", 0.5)))
    assert rec["properties"]["thin_wall_location_two"] == "Side2"


def test_an_open_profile_path_gives_its_sketch_curves():
    sketch = fx.Obj("Sketch", timelineObject=fx.Obj("TimelineObject", index=2))
    line = fx.Obj("SketchLine", parentSketch=sketch, worldGeometry=fx.Obj("Line3D", evaluator=fx.Obj(
        "CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 2.0), getPointAtParameter=lambda t: (True, fx.P(t)))))
    sketch.sketchCurves = fx.Coll([line])
    sketch.sketchTexts = fx.Coll([])
    path = fx.Coll([fx.Obj("PathEntity", entity=line)])
    path.objectType = "adsk::fusion::Path"
    rec = _read(isThinExtrude=True, thinExtrudeWallLocationOne=1, profile=path)
    assert [(p["kind"], p["sketch_index"], p["curve_id"]) for p in _picks(rec, "profile")] == [("sketch_curve", 2, "c0")]


@pytest.mark.parametrize("loops, holed", [(1, False), (2, True)])
def test_a_thin_extrude_records_whether_a_profile_has_holes(loops, holed):
    profile = fx.face(fx.body())
    profile.profileLoops = fx.Coll(range(loops))
    rec = _read(isThinExtrude=True, thinExtrudeWallLocationOne=0, profile=profile)
    assert rec["properties"]["thin_profile_has_holes"] is holed
