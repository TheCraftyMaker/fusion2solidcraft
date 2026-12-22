import fusion as fx
import fusion_sketch as fs
from fusion_bundle_export.export_picks import body_pick, edge_pick, face_pick, read_picks


def test_face_pick_point_on_face():
    owner = fx.body("B1")
    f = fx.face(owner, point=(1.5, 2.5, 3.5), area=7.25, surface="Cylinder")
    assert face_pick(f) == {"kind": "face", "token": f.entityToken, "body_token": owner.entityToken,
                            "point_cm": [1.5, 2.5, 3.5], "surface": "Cylinder", "area_cm2": 7.25}


def test_edge_pick_mid_point():
    owner = fx.body()
    e = fx.edge(owner, start=1.0, end=5.0, length=4.0, curve="Arc3D")
    rec = edge_pick(e, "edges.0")
    assert rec["point_cm"] == [3.0, 0.0, 0.0]
    assert (rec["curve"], rec["length_cm"], rec["role"]) == ("Arc3D", 4.0, "edges.0")
    assert rec["body_token"] == owner.entityToken


def test_body_pick_uses_native_token_of_a_proxy():
    native = fx.body("Body1", "Supports")
    proxy = fx.body("Body1", "Supports", nativeObject=native)
    rec = body_pick(proxy)
    assert rec == {"kind": "body", "token": native.entityToken, "name": "Body1", "component": "Supports"}


def test_face_owner_proxy_gives_native_body_token():
    native = fx.body()
    proxy = fx.body(nativeObject=native)
    assert face_pick(fx.face(proxy))["body_token"] == native.entityToken


def test_a_collection_that_has_an_object_type_is_iterated():
    tools = fx.Coll([fx.body("B")])
    tools.objectType = "adsk::core::ObjectCollection"
    picks, unreadable = read_picks(fx.Obj("CombineFeature", toolBodies=tools), [("toolBodies", "tools")])
    assert [p["name"] for p in picks] == ["B"] and unreadable == []


def test_read_picks_accepts_one_entity_a_collection_and_none():
    a, b = fx.body("A"), fx.body("B")
    feature = fx.Obj("CombineFeature", targetBody=a, toolBodies=fx.Coll([b]), extra=None)
    picks, unreadable = read_picks(feature, [("targetBody", "target"), ("toolBodies", "tools"), ("extra", "x")])
    assert [(p["name"], p["role"]) for p in picks] == [("A", "target"), ("B", "tools")]
    assert unreadable == []


def _sketch_with_curves(timeline_index):
    line = fs.line((0, 0, 0), (2, 0, 0))
    arc = fs.curve("SketchArc", fx.Obj("Arc3D", center=fx.P(0), normal=fx.P(0, 0, 1), radius=1.0, startAngle=0.0,
                                       endAngle=1.5, referenceVector=fx.P(1), startPoint=fx.P(1), endPoint=fx.P(0, 1)))
    text = fx.Obj("SketchText", text="HI", boundingBox=fx.Obj("BoundingBox3D", minPoint=fx.P(0, 0, 0), maxPoint=fx.P(2, 4, 0)))
    sk = fs.sketch("S", curves=[line, arc], texts=[text])
    sk.timelineObject = fx.Obj("TimelineObject", index=timeline_index)
    sk.sketchToModelSpace = lambda p: fx.P(p.x + 10, p.y, p.z)
    for c in (line, arc):
        c.parentSketch = sk
        c.worldGeometry = fx.Obj("Line3D", evaluator=fx.Obj(
            "CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 4.0),
            getPointAtParameter=lambda t: (True, fx.P(t, 5.0, 6.0))))
    text.parentSketch = sk
    return line, arc, text


def test_sketch_curve_pick_uses_the_sketch_record_ids():
    line, arc, text = _sketch_with_curves(7)
    from fusion_bundle_export.export_picks import sketch_curve_pick
    assert sketch_curve_pick(arc, "tool") == {"kind": "sketch_curve", "sketch_index": 7, "curve_id": "c1",
                                              "point": [2.0, 5.0, 6.0], "role": "tool"}
    assert sketch_curve_pick(line)["curve_id"] == "c0"
    rec = sketch_curve_pick(text)
    assert (rec["curve_id"], rec["point"]) == ("c2", [11, 2, 0])


def test_read_picks_gives_sketch_curves_a_record():
    line, arc, text = _sketch_with_curves(3)
    picks, unreadable = read_picks(fx.Obj("SplitBodyFeature", splittingTool=arc), [("splittingTool", "tool")])
    assert picks[0]["kind"] == "sketch_curve" and unreadable == []


def test_profile_pick_maps_the_sketch_space_centroid_to_world():
    from fusion_bundle_export.export_picks import profile_pick
    assert profile_pick(fs.profile(), "profile") == {"kind": "profile", "sketch_index": 5, "point_cm": [102.0, 201.5, 300.0],
                                                   "area_cm2": 3.0, "role": "profile"}


def test_a_failing_pick_goes_to_unreadable_and_keeps_the_others():
    line, arc, text = _sketch_with_curves(3)
    stranger = fs.line((9, 9, 9), (8, 8, 8))
    stranger.parentSketch = arc.parentSketch
    stranger.worldGeometry = arc.worldGeometry
    b = fx.body("B")
    feature = fx.Obj("SplitBodyFeature", splitBodies=fx.Coll([b]), splittingTool=stranger)
    picks, unreadable = read_picks(feature, [("splitBodies", "bodies"), ("splittingTool", "tool")])
    assert [p["kind"] for p in picks] == ["body"]
    assert unreadable == ["SketchLine"]


def _circle(start, end):
    """A closed edge: its first and last point are the same."""
    def at(t):
        return True, fx.P(1.0 if t in (start, end) else t, 0.0, 0.0)
    evaluator = fx.Obj("CurveEvaluator3D", getParameterExtents=lambda: (True, start, end), getPointAtParameter=at)
    return fx.Obj("BRepEdge", body=fx.body(), length=3.0, geometry=fx.Obj("Circle3D"), evaluator=evaluator)


def test_closed_edge_pick_is_not_at_the_seam():
    """The middle of a parameter range that runs from -pi to pi is the seam vertex, which also lies on the seam edge."""
    assert edge_pick(_circle(-3.0, 3.0))["point_cm"] == [-1.5, 0.0, 0.0]
    assert edge_pick(_circle(0.0, 4.0))["point_cm"] == [1.0, 0.0, 0.0]


def _feature(name, index, kind="ExtrudeFeature"):
    return fx.Obj(kind, name=name, timelineObject=fx.Obj("TimelineObject", index=index))


def test_a_feature_is_picked_by_timeline_index_and_name():
    pattern = fx.Obj("MirrorFeature", inputEntities=fx.Coll([_feature("Extrude1", 4), _feature("Hole1", 6, "HoleFeature")]))
    picks, unreadable = read_picks(pattern, [("inputEntities", "inputs")])
    assert picks == [{"kind": "feature", "index": 4, "name": "Extrude1", "role": "inputs"},
                     {"kind": "feature", "index": 6, "name": "Hole1", "role": "inputs"}]
    assert unreadable == []


def test_a_fillet_edge_set_is_not_a_feature_pick():
    owner = fx.body()
    edge_set = fx.Obj("ConstantRadiusFilletEdgeSet", edges=fx.Coll([fx.edge(owner)]))
    picks, _ = read_picks(fx.Obj("FilletFeature", edgeSets=fx.Coll([edge_set])), [("edgeSets", "edges")])
    assert [p["kind"] for p in picks] == ["edge"]


def test_an_occurrence_is_picked_by_name_and_component():
    occ = fx.Obj("Occurrence", name="Window:1", component=fx.Obj("Component", name="Window"))
    picks, unreadable = read_picks(fx.Obj("MirrorFeature", inputEntities=fx.Coll([occ])), [("inputEntities", "inputs")])
    assert picks == [{"kind": "occurrence", "name": "Window:1", "component": "Window", "role": "inputs"}]
    assert unreadable == []


def test_a_feature_without_a_timeline_object_is_unreadable():
    bad = fx.Obj("ExtrudeFeature", name="E", timelineObject=fx.Raises())
    picks, unreadable = read_picks(fx.Obj("MirrorFeature", inputEntities=fx.Coll([bad])), [("inputEntities", "inputs")])
    assert picks == [] and unreadable == ["ExtrudeFeature"]


def test_an_edge_set_that_gives_no_edges_is_listed_as_unreadable():
    owner = fx.body()
    full = fx.Obj("EqualDistanceChamferEdgeSet", edges=fx.Coll([fx.edge(owner)]))
    empty = fx.Obj("EqualDistanceChamferEdgeSet", edges=fx.Coll([]))
    picks, unreadable = read_picks(fx.Obj("ChamferFeature", edgeSets=fx.Coll([full, empty])), [("edgeSets", "edges")])
    assert [p["role"] for p in picks] == ["edges.0"]
    assert unreadable == ["EqualDistanceChamferEdgeSet with no edges"]


def test_a_fillet_edge_set_that_gives_no_edges_is_listed_as_unreadable():
    edge_set = fx.Obj("ConstantRadiusFilletEdgeSet", edges=None)
    picks, unreadable = read_picks(fx.Obj("FilletFeature", edgeSets=fx.Coll([edge_set])), [("edgeSets", "edges")])
    assert picks == [] and unreadable == ["ConstantRadiusFilletEdgeSet with no edges"]
