import pytest

import fusion as fx

import fusion_sketch as fs
import fusion_rollback as fr
from fusion_bundle_export.export_features import export_features, read_feature
from feature_support import check_schema, full_extrude, param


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
    ext = full_extrude(operation=1, isThinExtrude=False, participantBodies=fx.Coll([plate, lid]))
    rec = read_feature(3, "Extrude1", "Extrude", ext)
    check_schema(rec)
    assert "read_errors" not in rec["properties"]
    assert [p["kind"] for p in rec["picks"]] == ["profile", "body", "body"]
    assert rec["picks"][1:] == [
        {"kind": "body", "token": plate.entityToken, "name": "Plate", "component": "Base", "role": "participant"},
        {"kind": "body", "token": lid.entityToken, "name": "Lid", "component": "Top", "role": "participant"},
    ]


def test_unreadable_participants_keep_the_profile_pick():
    ext = full_extrude()
    del ext.participantBodies
    rec = read_feature(3, "Extrude1", "Extrude", ext)
    assert [p["kind"] for p in rec["picks"]] == ["profile"]
    assert any("participant" in e for e in rec["properties"]["read_errors"])
    check_schema(rec)


def test_symmetric_extrude_records_full_length_from_symmetric_extent():
    """Fusion gives a symmetric extrude's extentDefinition as a DistanceExtentDefinition without the full-length flag;
    the flag is on symmetricExtent."""
    for full in (True, False):
        ext = full_extrude(isThinExtrude=False, extentDefinition=fx.Obj("DistanceExtentDefinition",
                                                                         distance=param("10 mm", 1.0)),
                            symmetricExtent=fx.Obj("SymmetricExtentDefinition", distance=param("10 mm", 1.0),
                                                   isFullLength=full))
        rec = read_feature(3, "Extrude1", "Extrude", ext)
        check_schema(rec)
        assert rec["properties"]["extent_one"] == {"type": "DistanceExtentDefinition", "isFullLength": full,
                                                   "distance": {"expression": "10 mm", "value": 1.0}}


@pytest.mark.parametrize("value, name", [(0, "Positive"), (1, "Negative"), (2, "Symmetric")])
def test_through_all_extrude_records_its_direction(value, name):
    ext = full_extrude(extentType=0, isThinExtrude=False, extentDefinition=fx.Obj("AllExtentDefinition", direction=value))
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
    es = fx.Obj("ConstantRadiusFilletEdgeSet", radius=param("1 mm", 0.1), continuity=1,
                edges=fx.Coll([fx.edge(b), fx.edge(b)]))
    return fx.Obj("FilletFeature", filletFeatureType=0, isG2=False, isRollingBallCorner=True, isTangentChain=True,
                  edgeSets=fx.Coll([es]))


def _chamfer_sets():
    b = fx.body()
    equal = fx.Obj("EqualDistanceChamferEdgeSet", distance=param("cham_d", 0.1), isTangentChain=False,
                   edges=fx.Coll([fx.edge(b)]))
    two = fx.Obj("TwoDistancesChamferEdgeSet", distanceOne=param("1 mm", 0.1), distanceTwo=param("3 mm", 0.3),
                 isFlipped=True, isTangentChain=True, edges=fx.Coll([fx.edge(b), fx.edge(b)]))
    angled = fx.Obj("DistanceAndAngleChamferEdgeSet", distance=param("2 mm", 0.2), angle=param("30 deg", 0.5236),
                    isFlipped=False, isTangentChain=False, edges=fx.Coll([fx.edge(b)]))
    return fx.Coll([equal, two, angled])


def _chamfer():
    return fx.Obj("ChamferFeature", cornerType=1, edgeSets=_chamfer_sets())


PER_TYPE = [
    ("Fillet", _fillet, {"fillet_feature_type": "Standard", "is_g2": False, "is_tangent_chain": True}, 2),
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
                              profiles=fx.Coll([fs.profile()])),
     {"depth": {"expression": "0.5 mm", "value": 0.05}}, 2),
    ("CopyPasteBody", lambda: fx.Obj("CopyPasteBody", sourceBody=fx.body("A")), {}, 1),
    ("Chamfer", _chamfer, {"corner_type": "Miter"}, 4),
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
    assert fil["properties"]["edge_sets"] == [{"type": "ConstantRadiusFilletEdgeSet", "continuity": "Tangent",
                                               "radius": {"expression": "1 mm", "value": 0.1}}]


def test_chamfer_records_each_edge_set_with_its_own_values_and_picks():
    rec = read_feature(3, "Chamfer1", "Chamfer", _chamfer())
    check_schema(rec)
    equal, two, angled = rec["properties"]["edge_sets"]
    assert equal == {"type": "EqualDistanceChamferEdgeSet", "distance": {"expression": "cham_d", "value": 0.1},
                     "distance_two": None, "angle": None, "is_flipped": None, "is_tangent_chain": False}
    assert two["type"] == "TwoDistancesChamferEdgeSet" and two["is_flipped"] is True and two["is_tangent_chain"] is True
    assert two["distance"] == {"expression": "1 mm", "value": 0.1}
    assert two["distance_two"] == {"expression": "3 mm", "value": 0.3} and two["angle"] is None
    assert angled["angle"] == {"expression": "30 deg", "value": 0.5236} and angled["distance_two"] is None
    assert [p["role"] for p in rec["picks"]] == ["edges.0", "edges.1", "edges.1", "edges.2"]


def test_a_failed_property_read_is_recorded_not_raised():
    rec = read_feature(0, "Shell1", "Shell", fx.Obj("ShellFeature", inputEntities=fx.Coll([])))
    check_schema(rec)
    assert "insideThickness: AttributeError" in rec["properties"]["read_errors"]


def test_unknown_pick_type_is_listed():
    rec = read_feature(0, "R", "Remove", fx.Obj("RemoveFeature", itemToRemove=fx.Obj("Occurrence")))
    assert rec["picks"] == [] and rec["properties"]["unreadable_picks"] == ["Occurrence"]


def test_offset_faces_reads_input_faces_after_rollback():
    owner = fx.body("A")
    off = fr.RolledFeature("OffsetFacesFeature", gates={"inputFaces": "before"}, distance=param("1 mm", 0.1),
                           inputFaces=fx.Coll([fx.face(owner)]), faces=fx.Coll([]))
    design = fr.open_design([("S", fs.sketch()), ("OffsetFaces1", off)])
    writer = fx.FakeWriter()
    assert export_features(design, writer, lambda *a: True) is True
    rec = writer.members["designs/root/features/1.json"]
    assert len(rec["picks"]) == 1 and rec["picks"][0]["body_token"] == owner.entityToken
    assert "designs/root/features/0.json" not in writer.members


def test_picks_read_at_marker_before_feature_and_marker_restored():
    ents = [("S%d" % i, fx.Obj("FilletFeature", edgeSets=fx.Coll([]))) for i in range(2)]
    design = fr.open_design(ents, marker=2)
    export_features(design, fx.FakeWriter(), lambda *a: True)
    assert design.timeline.moves == [0, 1, 2]
