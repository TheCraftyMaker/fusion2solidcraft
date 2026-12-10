import json
from pathlib import Path

import pytest

import fusion as fx
from fusion2solidcraft.bundle import validate
from fusion_bundle_export.export_features import export_features, read_feature

SCHEMA = Path(__file__).resolve().parents[2] / "converter" / "fusion2solidcraft" / "schema" / "feature.schema.json"


def check_schema(record):
    assert validate(record, json.loads(SCHEMA.read_text(encoding="utf-8"))) == []


from test_picks import _profile


def param(expr, value):
    return fx.Obj("ModelParameter", expression=expr, value=value)


def test_feature_json_extrude():
    owner = fx.body()
    prof = fx.face(owner, point=(1, 2, 3), area=4.0)
    ext = fx.extrude(operation=1, extentType=1, hasTwoExtents=True,
                 extentDefinition=fx.Obj("TwoSidesDistanceExtentDefinition"),
                 extentOne=fx.Obj("DistanceExtentDefinition", distance=param("-detail_depth", -0.1)),
                 extentTwo=fx.Obj("DistanceExtentDefinition", distance=param("2 mm", 0.2)),
                 taperAngleOne=param("0 deg", 0.0), taperAngleTwo=param("0 deg", 0.0),
                 startExtent=fx.Obj("ProfilePlaneStartDefinition"), isSolid=True, isThinExtrude=False, profile=prof)
    rec = read_feature(3, "Extrude1", "Extrude", ext)
    check_schema(rec)
    p = rec["properties"]
    assert (p["operation"], p["extent_type"], p["has_two_extents"]) == ("Cut", "TwoSides", True)
    assert p["extent_one"] == {"type": "DistanceExtentDefinition", "distance": {"expression": "-detail_depth", "value": -0.1}}
    assert p["extent_two"] == {"type": "DistanceExtentDefinition", "distance": {"expression": "2 mm", "value": 0.2}}
    assert "read_errors" not in p
    assert rec["picks"] == [{"kind": "face", "token": prof.entityToken, "body_token": owner.entityToken,
                             "point_cm": [1, 2, 3], "surface": "Plane", "area_cm2": 4.0, "role": "profile"}]


def test_extrude_records_its_participant_bodies():
    plate, lid = fx.body("Plate", "Base"), fx.body("Lid", "Top")
    ext = _full_extrude(operation=1, isThinExtrude=False, participantBodies=fx.Coll([plate, lid]))
    rec = read_feature(3, "Extrude1", "Extrude", ext)
    check_schema(rec)
    assert "read_errors" not in rec["properties"]
    assert [p["kind"] for p in rec["picks"]] == ["profile", "body", "body"]
    assert rec["picks"][1:] == [
        {"kind": "body", "token": plate.entityToken, "name": "Plate", "component": "Base", "role": "participant"},
        {"kind": "body", "token": lid.entityToken, "name": "Lid", "component": "Top", "role": "participant"},
    ]


def test_unreadable_participants_keep_the_profile_pick():
    ext = _full_extrude()
    del ext.participantBodies
    rec = read_feature(3, "Extrude1", "Extrude", ext)
    assert [p["kind"] for p in rec["picks"]] == ["profile"]
    assert any("participant" in e for e in rec["properties"]["read_errors"])
    check_schema(rec)


def test_symmetric_extrude_records_full_length_from_symmetric_extent():
    """Fusion gives a symmetric extrude's extentDefinition as a DistanceExtentDefinition without the full-length flag;
    the flag is on symmetricExtent."""
    for full in (True, False):
        ext = _full_extrude(isThinExtrude=False, extentDefinition=fx.Obj("DistanceExtentDefinition",
                                                                         distance=param("10 mm", 1.0)),
                            symmetricExtent=fx.Obj("SymmetricExtentDefinition", distance=param("10 mm", 1.0),
                                                   isFullLength=full))
        rec = read_feature(3, "Extrude1", "Extrude", ext)
        check_schema(rec)
        assert rec["properties"]["extent_one"] == {"type": "DistanceExtentDefinition", "isFullLength": full,
                                                   "distance": {"expression": "10 mm", "value": 1.0}}


@pytest.mark.parametrize("value, name", [(0, "Positive"), (1, "Negative"), (2, "Symmetric")])
def test_through_all_extrude_records_its_direction(value, name):
    ext = _full_extrude(extentType=0, isThinExtrude=False, extentDefinition=fx.Obj("AllExtentDefinition", direction=value))
    rec = read_feature(3, "Extrude1", "Extrude", ext)
    check_schema(rec)
    assert rec["properties"]["extent_one"] == {"type": "AllExtentDefinition", "direction": name}


def test_extrude_one_sided_reads_taper_angle_and_no_second_extent():
    ext = fx.extrude(operation=3, extentType=0, hasTwoExtents=False,
                 extentDefinition=fx.Obj("DistanceExtentDefinition", distance=param("5 mm", 0.5)),
                 taperAngle=param("0 deg", 0.0), startExtent=fx.Obj("ProfilePlaneStartDefinition"), isSolid=True,
                 isThinExtrude=False, profile=fx.Coll([]))
    p = read_feature(0, "E", "Extrude", ext)["properties"]
    assert (p["operation"], p["extent_two"], p["taper_angle_one"]["expression"]) == ("NewBody", None, "0 deg")


def _fillet():
    b = fx.body()
    es = fx.Obj("ConstantRadiusFilletEdgeSet", radius=param("1 mm", 0.1), edges=fx.Coll([fx.edge(b), fx.edge(b)]))
    return fx.Obj("FilletFeature", filletFeatureType=1, isG2=False, isRollingBallCorner=True, isTangentChain=True,
                  edgeSets=fx.Coll([es]))


PER_TYPE = [
    ("Fillet", _fillet, {"fillet_feature_type": "Constant", "is_g2": False, "is_tangent_chain": True}, 2),
    ("Shell", lambda: fx.Obj("ShellFeature", shellType=0, insideThickness=param("body_wall_thickness", 0.2),
                             outsideThickness=param("0 mm", 0.0), isTangentChain=True,
                             inputEntities=fx.Coll([fx.face(fx.body())])),
     {"shell_type": "Sharp", "inside_thickness": {"expression": "body_wall_thickness", "value": 0.2}}, 1),
    ("OffsetFaces", lambda: fx.Obj("OffsetFacesFeature", distance=param("1 mm", 0.1),
                                   inputFaces=fx.Coll([fx.face(fx.body())])),
     {"distance": {"expression": "1 mm", "value": 0.1}}, 1),
    ("Combine", lambda: fx.Obj("CombineFeature", operation=1, isKeepToolBodies=False, isNewComponent=False,
                               targetBody=fx.body("A"), toolBodies=fx.Coll([fx.body("B"), fx.body("C")])),
     {"operation": "Cut", "is_keep_tool_bodies": False}, 3),
    ("SplitBody", lambda: fx.Obj("SplitBodyFeature", isSplittingToolExtended=True,
                                 splitBodies=fx.Coll([fx.body("A")]), splittingTool=fx.face(fx.body("A"))),
     {"is_splitting_tool_extended": True}, 2),
    ("Remove", lambda: fx.Obj("RemoveFeature", itemToRemove=fx.body("A")), {}, 1),
    ("DeleteFace", lambda: fx.Obj("DeleteFaceFeature", deletedFaces=fx.Coll([fx.face(fx.body())])), {}, 1),
    ("Move", lambda: fx.Obj("MoveFeature", transform=fx.Matrix(1, 2, 3), inputEntities=fx.Coll([fx.body("A")])),
     {}, 1),
    ("Emboss", lambda: fx.Obj("EmbossFeature", depth=param("0.5 mm", 0.05), horizontalDistance=param("0 mm", 0.0),
                              verticalDistance=param("0 mm", 0.0), rotationAngle=param("0 deg", 0.0),
                              isTangentChain=True, inputFaces=fx.Coll([fx.face(fx.body())]),
                              profiles=fx.Coll([_profile()])),
     {"depth": {"expression": "0.5 mm", "value": 0.05}}, 2),
    ("CopyPasteBody", lambda: fx.Obj("CopyPasteBody", sourceBody=fx.body("A")), {}, 1),
]


@pytest.mark.parametrize("kind,make,expected,pick_count", PER_TYPE, ids=[t[0] for t in PER_TYPE])
def test_feature_json_per_type(kind, make, expected, pick_count):
    rec = read_feature(5, kind + "1", kind, make())
    check_schema(rec)
    for key, value in expected.items():
        assert rec["properties"][key] == value
    assert len(rec["picks"]) == pick_count
    assert "read_errors" not in rec["properties"]


def test_move_transform_and_fillet_edges_and_body_picks():
    mv = PER_TYPE[7][1]()
    rec = read_feature(1, "Move1", "Move", mv)
    assert rec["properties"]["transform"][3] == 1 and rec["properties"]["transform"][11] == 3
    assert rec["picks"][0]["kind"] == "body" and rec["picks"][0]["component"] == "Body"
    fil = read_feature(2, "Fillet1", "Fillet", _fillet())
    assert [p["role"] for p in fil["picks"]] == ["edges.0", "edges.0"]
    assert fil["properties"]["edge_sets"] == [{"type": "ConstantRadiusFilletEdgeSet",
                                               "radius": {"expression": "1 mm", "value": 0.1}}]


def test_a_failed_property_read_is_recorded_not_raised():
    rec = read_feature(0, "Shell1", "Shell", fx.Obj("ShellFeature", inputEntities=fx.Coll([])))
    check_schema(rec)
    assert "insideThickness: AttributeError" in rec["properties"]["read_errors"]


def test_unknown_pick_type_is_listed():
    rec = read_feature(0, "R", "Remove", fx.Obj("RemoveFeature", itemToRemove=fx.Obj("Occurrence")))
    assert rec["picks"] == [] and rec["properties"]["unreadable_picks"] == ["Occurrence"]


def test_offset_faces_reads_input_faces_after_rollback():
    owner = fx.body("A")
    off = fx.RolledFeature("OffsetFacesFeature", gates={"inputFaces": "before"}, distance=param("1 mm", 0.1),
                           inputFaces=fx.Coll([fx.face(owner)]), faces=fx.Coll([]))
    design = fx.open_design([("S", fx.sketch()), ("OffsetFaces1", off)])
    writer = fx.FakeWriter()
    assert export_features(design, writer, lambda *a: True) is True
    rec = writer.members["designs/root/features/1.json"]
    assert len(rec["picks"]) == 1 and rec["picks"][0]["body_token"] == owner.entityToken
    assert "designs/root/features/0.json" not in writer.members


def test_picks_read_at_marker_before_feature_and_marker_restored():
    ents = [("S%d" % i, fx.Obj("FilletFeature", edgeSets=fx.Coll([]))) for i in range(2)]
    design = fx.open_design(ents, marker=2)
    export_features(design, fx.FakeWriter(), lambda *a: True)
    assert design.timeline.moves == [0, 1, 2]


def test_sketch_curve_pick_validates_against_the_schema():
    from test_picks import _sketch_with_curves
    _, arc, text = _sketch_with_curves(4)
    rec = read_feature(9, "Split1", "SplitBody", fx.Obj("SplitBodyFeature", isSplittingToolExtended=False,
                                                       splitBodies=fx.Coll([fx.body()]), splittingTool=arc))
    check_schema(rec)
    assert rec["picks"][-1]["kind"] == "sketch_curve"


def _full_extrude(**over):
    attrs = dict(operation=3, extentType=2, hasTwoExtents=False,
                 extentDefinition=fx.Obj("DistanceExtentDefinition", distance=param("5 mm", 0.5)),
                 symmetricExtent=fx.Obj("SymmetricExtentDefinition", distance=param("5 mm", 0.5), isFullLength=True),
                 taperAngle=param("0 deg", 0.0),
                 startExtent=fx.Obj("OffsetStartDefinition", offset=param("1 mm", 0.1)),
                 isSolid=True, isThinExtrude=True, thinExtrudeWallThicknessOne=param("0.5 mm", 0.05),
                 profile=fx.Coll([_profile()]))
    attrs.update(over)
    return fx.extrude(**attrs)


def test_a_full_extrude_record_validates_and_has_the_offset():
    rec = read_feature(3, "Extrude1", "Extrude", _full_extrude())
    check_schema(rec)
    assert rec["properties"]["start_extent"] == {"type": "OffsetStartDefinition",
                                                 "offset": {"expression": "1 mm", "value": 0.1}}
    assert rec["picks"][0]["kind"] == "profile"


@pytest.mark.parametrize("field,value", [("operation", "Weld"), ("extent_type", "Both"), ("has_two_extents", "yes"),
                                         ("is_solid", 1.5)])
def test_the_schema_pins_the_extrude_properties(field, value):
    rec = read_feature(3, "Extrude1", "Extrude", _full_extrude())
    rec["properties"][field] = value
    assert validate(rec, json.loads(SCHEMA.read_text(encoding="utf-8"))) != []


def test_other_types_keep_open_properties():
    rec = read_feature(1, "Move1", "Move", fx.Obj("MoveFeature", transform=fx.Matrix(), inputEntities=fx.Coll([])))
    rec["properties"]["anything"] = {"x": 1}
    check_schema(rec)


def test_an_extrude_that_failed_to_read_still_validates():
    rec = read_feature(187, "Extrude42", "Extrude", fx.Obj("ExtrudeFeature", hasTwoExtents=False))
    assert rec["properties"]["read_errors"]
    check_schema(rec)


@pytest.mark.parametrize("key", ["operation", "extent_type", "extent_one"])
def test_an_extrude_record_missing_a_pinned_key_is_refused(key):
    rec = read_feature(3, "Extrude1", "Extrude", _full_extrude())
    del rec["properties"][key]
    errors = validate(rec, json.loads(SCHEMA.read_text(encoding="utf-8")))
    assert errors and key in " ".join(errors)


def _linked_design(linked):
    """A Body-side item that reports state 4 and cannot read its own properties, over the linked features."""
    return fx.open_design([("Sketch1", fx.sketch()), ("Extrude42", fx.linked_item("Extrude42", linked))])


def test_linked_feature_reads_properties_and_picks_from_the_linked_feature():
    owner = fx.body("Window", "Window")
    prof = fx.face(owner, point=(1, 2, 3), area=4.0)
    linked = _full_extrude(operation=1, isThinExtrude=False, profile=prof, name="Extrude16",
                           parentComponent=fx.Obj("Component", name="Window"), healthState=0, errorOrWarningMessage="")
    writer = fx.FakeWriter()
    assert export_features(_linked_design([linked]), writer, lambda *a: True) is True
    rec = writer.members["designs/root/features/1.json"]
    check_schema(rec)
    assert rec["type"] == "Extrude" and rec["name"] == "Extrude42"
    assert rec["linked_from"] == {"name": "Extrude16", "component": "Window"}
    assert rec["properties"]["operation"] == "Cut"
    assert "read_errors" not in rec["properties"]
    assert [p["kind"] for p in rec["picks"]] == ["face"]
    assert rec["picks"][0]["body_token"] == owner.entityToken


def test_several_linked_features_are_all_recorded():
    linked = [_full_extrude(isThinExtrude=False, name=n, parentComponent=fx.Obj("Component", name=c), healthState=0,
                            errorOrWarningMessage="") for n, c in (("A", "W1"), ("B", "W2"))]
    writer = fx.FakeWriter()
    export_features(_linked_design(linked), writer, lambda *a: True)
    rec = writer.members["designs/root/features/1.json"]
    check_schema(rec)
    assert rec["linked_from"] == [{"name": "A", "component": "W1"}, {"name": "B", "component": "W2"}]


def test_plain_feature_has_no_linked_from():
    writer = fx.FakeWriter()
    design = fx.open_design([("Remove1", fx.Obj("RemoveFeature", itemToRemove=fx.body()))])
    export_features(design, writer, lambda *a: True)
    assert "linked_from" not in writer.members["designs/root/features/0.json"]


def test_linked_feature_is_read_with_the_marker_before_it():
    linked = fx.RolledFeature("ExtrudeFeature", gates={"profile": "before"}, profile=fx.face(fx.body()),
                              name="Extrude16", parentComponent=fx.Obj("Component", name="Window"), healthState=0,
                              errorOrWarningMessage="", operation=3, participantBodies=fx.Coll([]),
                              timelineObject=fx.Obj("TimelineObject", index=0))
    design = fx.open_design([("Extrude16", linked), ("Extrude42", fx.linked_item("Extrude42", [linked]))])
    writer = fx.FakeWriter()
    export_features(design, writer, lambda *a: True)
    assert [p["kind"] for p in writer.members["designs/root/features/1.json"]["picks"]] == ["face"]
    assert design.timeline.markerPosition == 2
