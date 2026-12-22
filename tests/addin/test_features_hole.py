"""Hole: the type, tap type, sizes, extent, placement, sketch points and thread data."""
import pytest

import fusion as fx

from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema, param


def extent(kind="DistanceExtentDefinition", **attrs):
    if kind == "DistanceExtentDefinition" and not attrs:
        attrs = {"distance": param("5 mm", 0.5)}
    return fx.Obj(kind, **attrs)


def sketch_point(x, y, z=0.0, index=1):
    sketch = fx.Obj("Sketch", timelineObject=fx.Obj("TimelineObject", index=index))
    return fx.Obj("SketchPoint", parentSketch=sketch, worldGeometry=fx.P(x, y, z))


def placement(kind="PointHolePositionDefinition", **attrs):
    return fx.Obj(kind, **attrs)


def thread_info(**over):
    attrs = dict(threadType="ISO Metric profile", threadDesignation="M6x1", threadClass="6H", threadSize="6.0",
                 isInternal=True, isRightHanded=True, isTapered=False, threadAngle=60.0, threadPitch=0.1,
                 majorDiameter=0.6, minorDiameter=0.4917, pitchDiameter=0.535)
    attrs.update(over)
    return fx.Obj("ThreadInfo", **attrs)


def cylinder_face(radius):
    return fx.Obj("BRepFace", geometry=fx.Obj("Cylinder", radius=radius))


def hole(**over):
    attrs = dict(holeType=0, holeTapType=0, holeDiameter=param("4 mm", 0.4), tipAngle=param("118.0 deg", 2.0595),
                 counterboreDiameter=None, counterboreDepth=None, countersinkDiameter=None, countersinkAngle=None,
                 extentDefinition=extent(), position=fx.P(1, 2, 3), direction=fx.P(0, 0, -1), isDefaultDirection=True,
                 holePositionDefinition=placement(), clearanceHoleInfo=None, tappedHoleInfo=None, thread=None,
                 participantBodies=fx.Coll([]), sideFaces=fx.Coll([]))
    attrs.update(over)
    return fx.Obj("HoleFeature", **attrs)


def read(entity):
    record = read_feature(3, "Hole1", "Hole", entity)
    check_schema(record)
    assert "read_errors" not in record["properties"]
    return record


def test_simple_blind_hole_record():
    p = read(hole())["properties"]
    assert p["hole_type"] == "Simple" and p["tap_type"] == "Simple"
    assert p["diameter"] == {"expression": "4 mm", "value": 0.4}
    assert p["tip_angle"] == {"expression": "118.0 deg", "value": 2.0595}
    assert p["extent"] == {"type": "DistanceExtentDefinition", "distance": {"expression": "5 mm", "value": 0.5},
                           "offset": None}
    assert p["position"] == [1, 2, 3] and p["direction"] == [0, 0, -1] and p["is_default_direction"] is True
    assert p["placement"] == {"type": "PointHolePositionDefinition"}
    assert p["sketch_points"] == [] and p["thread"] is None and p["clearance"] is None and p["drill_diameter_cm"] is None


@pytest.mark.parametrize("value, name", [(1, "Counterbore"), (2, "Countersink")])
def test_counterbore_and_countersink_names(value, name):
    over = dict(holeType=value)
    if value == 1:
        over.update(counterboreDiameter=param("8 mm", 0.8), counterboreDepth=param("3 mm", 0.3))
    else:
        over.update(countersinkDiameter=param("8 mm", 0.8), countersinkAngle=param("90 deg", 1.5708))
    p = read(hole(**over))["properties"]
    assert p["hole_type"] == name
    size = p["cb_diameter"] if value == 1 else p["cs_diameter"]
    assert size == {"expression": "8 mm", "value": 0.8}


@pytest.mark.parametrize("kind", ["ThroughAllExtentDefinition", "AllExtentDefinition"])
def test_through_all_extent(kind):
    p = read(hole(extentDefinition=extent(kind)))["properties"]
    assert p["extent"] == {"type": kind, "distance": None, "offset": None}


def test_to_face_extent_records_the_target_pick():
    body = fx.Obj("BRepBody", name="Body1")
    face = fx.Obj("BRepFace", pointOnFace=fx.P(1, 1, 1), body=body, geometry=fx.Obj("Plane"), area=2.0)
    record = read(hole(extentDefinition=extent("ToEntityExtentDefinition", entity=face, offset=param("0 mm", 0.0))))
    assert record["properties"]["extent"]["offset"] == {"expression": "0 mm", "value": 0.0}
    assert [(p["kind"], p["role"]) for p in record["picks"]] == [("face", "to")]


def test_sketch_point_placements_record_each_point_and_its_sketch():
    one = read(hole(holePositionDefinition=placement("SketchPointHolePositionDefinition",
                                                     sketchPoint=sketch_point(1, 0))))["properties"]
    assert one["sketch_points"] == [{"sketch_index": 1, "point_cm": [1, 0, 0.0]}]
    many = fx.Coll([sketch_point(1, 0), sketch_point(2, 0, index=2)])
    two = read(hole(holePositionDefinition=placement("SketchPointsHolePositionDefinition", sketchPoints=many)))["properties"]
    assert two["placement"] == {"type": "SketchPointsHolePositionDefinition"}
    assert [p["sketch_index"] for p in two["sketch_points"]] == [1, 2]


def test_placement_offsets_and_edge_position():
    offsets = placement("PlaneAndOffsetsHolePositionDefinition", planarEntity=None, edgeOne=None, edgeTwo=None,
                        offsetOne=param("5 mm", 0.5), offsetTwo=None)
    p = read(hole(holePositionDefinition=offsets))["properties"]["placement"]
    assert p == {"type": "PlaneAndOffsetsHolePositionDefinition", "offset_one": {"expression": "5 mm", "value": 0.5},
                 "offset_two": None}
    on_edge = placement("OnEdgeHolePositionDefinition", position=1, edge=None, planarEntity=None)
    assert read(hole(holePositionDefinition=on_edge))["properties"]["placement"]["edge_position"] == "Mid"


def test_tapped_hole_thread_record():
    thread = fx.Obj("ThreadFeature", threadInfo=thread_info(), isModeled=False, isFullLength=False,
                    isRightHanded=False, threadLength=param("4 mm", 0.4), threadOffset=param("0 mm", 0.0))
    p = read(hole(holeTapType=2, thread=thread, sideFaces=fx.Coll([cylinder_face(0.25)])))["properties"]
    assert p["tap_type"] == "Tapped" and p["drill_diameter_cm"] == pytest.approx(0.5)
    t = p["thread"]
    assert t["designation"] == "M6x1" and t["class"] == "6H" and t["thread_type"] == "ISO Metric profile"
    assert t["is_right_handed"] is False and t["is_modeled"] is False and t["is_full_length"] is False
    assert t["length"] == {"expression": "4 mm", "value": 0.4} and t["minor_diameter_cm"] == 0.4917


def test_tapped_hole_without_a_thread_feature_uses_the_tapped_hole_info():
    p = read(hole(holeTapType=3, tappedHoleInfo=thread_info(isTapered=True)))["properties"]
    assert p["tap_type"] == "TaperTapped" and p["thread"]["is_tapered"] is True
    assert p["thread"]["is_modeled"] is None and p["thread"]["length"] is None


def test_clearance_hole_record():
    info = fx.Obj("ClearanceHoleInfo", standard="ISO", fastenerType="Hex Head Bolt", size="M6", fit=1)
    p = read(hole(holeTapType=1, clearanceHoleInfo=info))["properties"]
    assert p["clearance"] == {"standard": "ISO", "fastener_type": "Hex Head Bolt", "size": "M6", "fit": "Normal"}


def test_an_unknown_enum_value_stays_a_number():
    p = read(hole(holeType=9, holeTapType=8))["properties"]
    assert p["hole_type"] == 9 and p["tap_type"] == 8


def test_participant_bodies_are_picked():
    body = fx.Obj("BRepBody", name="Body1", parentComponent=fx.Obj("Component", name="Root"), nativeObject=None)
    picks = read(hole(participantBodies=fx.Coll([body])))["picks"]
    assert [(p["kind"], p["role"], p["name"]) for p in picks] == [("body", "participant", "Body1")]
