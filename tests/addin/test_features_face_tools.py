"""Draft, Scale, Split Face and Replace Face: the property records and the picks."""
import fusion as fx

import fusion_sketch as fs
from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema


def angle(text="5 deg", value=0.0873, role="Angle"):
    return fx.Obj("ModelParameter", expression=text, value=value, role=role)


def body():
    return fx.body()


def plane(name="XY"):
    geometry = fx.Obj("Plane", origin=fx.P(0, 0, 0), normal=fx.P(0, 0, 1))
    return fx.Obj("ConstructionPlane", name=name, geometry=geometry)


def draft(**over):
    owner = body()
    attrs = dict(inputFaces=fx.Coll([fx.face(owner)]), plane=plane(), draftType=0, fixedPlaneAngleMode=0,
                 isDirectionFlipped=False, isTangentChain=True, partingLineCurves=[],
                 draftDefinition=fx.Obj("AngleExtentDefinition", angle=angle(), isSymmetric=False))
    attrs.update(over)
    return fx.Obj("DraftFeature", **attrs)


def test_fixed_plane_draft_record():
    rec = read_feature(3, "Draft1", "Draft", draft())
    check_schema(rec)
    p = rec["properties"]
    assert p["draft_type"] == "FixedPlane" and p["angle_mode"] == "Relative"
    assert p["is_direction_flipped"] is False and p["is_tangent_chain"] is True
    assert p["extent"] == {"type": "AngleExtentDefinition", "is_symmetric": False,
                           "angle": {"expression": "5 deg", "value": 0.0873, "role": "Angle"}}
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("face", "faces"), ("plane", "plane")]
    assert "read_errors" not in p and "unreadable_picks" not in p


def test_two_sides_draft_record():
    extent = fx.Obj("TwoSidesAngleExtentDefinition", angleOne=angle("3 deg", 0.0524), angleTwo=angle("4 deg", 0.0698))
    p = read_feature(3, "Draft1", "Draft", draft(draftDefinition=extent))["properties"]
    assert p["extent"]["type"] == "TwoSidesAngleExtentDefinition"
    assert p["extent"]["angle_one"]["expression"] == "3 deg" and p["extent"]["angle_two"]["expression"] == "4 deg"


def test_parting_line_draft_record_holds_its_curves_and_type():
    rec = read_feature(3, "Draft1", "Draft", draft(draftType=1, partingLineType=0, partingLineCurves=[plane("Plane1")]))
    check_schema(rec)
    assert rec["properties"]["draft_type"] == "PartingLine" and rec["properties"]["parting_line_type"] == "Fixed"
    assert rec["picks"][-1]["kind"] == "plane" and rec["picks"][-1]["role"] == "parting"


def test_fixed_plane_draft_reads_no_parting_line_type():
    p = read_feature(3, "Draft1", "Draft", draft(partingLineType=fx.Raises(), partingLineCurves=fx.Raises()))["properties"]
    assert p["parting_line_type"] is None and p["read_errors"] == ["picks parting: RuntimeError"]


def scale(**over):
    attrs = dict(inputEntities=fx.Coll([body()]), point=fx.Obj("ConstructionPoint", geometry=fx.P(1, 2, 3)),
                 isUniform=True, scaleFactor=angle("2", 2.0, "ScaleFactor"))
    attrs.update(over)
    return fx.Obj("ScaleFeature", **attrs)


def test_uniform_scale_record():
    rec = read_feature(3, "Scale1", "Scale", scale())
    check_schema(rec)
    p = rec["properties"]
    assert p["is_uniform"] is True and p["origin_cm"] == [1, 2, 3]
    assert p["factor"] == {"expression": "2", "value": 2.0, "role": "ScaleFactor"}
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("body", "bodies")]


def test_non_uniform_scale_about_a_sketch_point_reads_its_world_point():
    point = fx.Obj("SketchPoint", geometry=fx.P(9, 9, 9), worldGeometry=fx.P(1, 0, 2))
    attrs = dict(point=point, isUniform=False, xScale=angle("2", 2.0, "XScale"), yScale=angle("1", 1.0, "YScale"),
                 zScale=angle("3", 3.0, "ZScale"))
    p = read_feature(3, "Scale2", "Scale", scale(**attrs))["properties"]
    assert p["origin_cm"] == [1, 0, 2] and p["factor"] is None
    assert [f["value"] for f in p["factors"]] == [2.0, 1.0, 3.0]


def test_scale_of_a_sketch_lists_it_as_unreadable():
    sketch = fx.Obj("Sketch", name="Sketch1")
    p = read_feature(3, "Scale1", "Scale", scale(inputEntities=fx.Coll([sketch])))["properties"]
    assert p["unreadable_picks"] == ["Sketch"]


def split_face(tool, split_type=0, **over):
    owner = body()
    attrs = dict(facesToSplit=fx.Coll([fx.face(owner)]), splittingTool=fx.Coll([tool]), splitType=split_type,
                 isSplittingToolExtended=True, directionEntity=None)
    attrs.update(over)
    return fx.Obj("SplitFaceFeature", **attrs)


def test_split_face_by_plane_record():
    rec = read_feature(3, "SplitFace1", "SplitFace", split_face(plane("Plane1")))
    check_schema(rec)
    assert rec["properties"] == {"split_type": "SurfaceIntersection", "is_splitting_tool_extended": True}
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("face", "faces"), ("plane", "tool")]


def test_split_face_along_a_vector_records_the_direction():
    axis = fx.Obj("ConstructionAxis", name="Z",
                  geometry=fx.Obj("InfiniteLine3D", origin=fx.P(0, 0, 0), direction=fx.P(0, 0, 1)))
    rec = read_feature(3, "SplitFace1", "SplitFace", split_face(fs.profile(), 1, directionEntity=axis))
    assert rec["properties"]["split_type"] == "AlongVector"
    assert rec["picks"][-1]["role"] == "direction" and rec["picks"][-1]["direction"] == [0, 0, 1]


def test_split_face_keeps_its_other_picks_when_the_direction_does_not_read():
    rec = read_feature(3, "SplitFace1", "SplitFace", split_face(plane(), directionEntity=fx.Raises()))
    assert rec["properties"]["read_errors"] == ["picks direction: RuntimeError"] and len(rec["picks"]) == 2


def test_replace_face_record():
    feature = fx.Obj("ReplaceFaceFeature", targetFaces=fx.Coll([plane("Plane1")]), isTangentChain=False)
    rec = read_feature(3, "ReplaceFace1", "ReplaceFace", feature)
    check_schema(rec)
    assert rec["properties"] == {"is_tangent_chain": False}
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("plane", "target")]
