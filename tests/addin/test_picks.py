import fusion as fx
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
    line = fx.line((0, 0, 0), (2, 0, 0))
    arc = fx.curve("SketchArc", fx.Obj("Arc3D", center=fx.P(0), normal=fx.P(0, 0, 1), radius=1.0, startAngle=0.0,
                                       endAngle=1.5, referenceVector=fx.P(1), startPoint=fx.P(1), endPoint=fx.P(0, 1)))
    text = fx.Obj("SketchText", text="HI", boundingBox=fx.Obj("BoundingBox3D", minPoint=fx.P(0, 0, 0), maxPoint=fx.P(2, 4, 0)))
    sk = fx.sketch("S", curves=[line, arc], texts=[text])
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


def _profile(sketch_index=5, centroid=(2.0, 1.5, 0.0), area=3.0):
    sk = fx.sketch("S")
    sk.timelineObject = fx.Obj("TimelineObject", index=sketch_index)
    sk.sketchToModelSpace = lambda p: fx.P(p.x + 100, p.y + 200, p.z + 300)
    return fx.Obj("Profile", parentSketch=sk,
                  areaProperties=lambda: fx.Obj("AreaProperties", centroid=fx.P(*centroid), area=area))


def test_profile_pick_maps_the_sketch_space_centroid_to_world():
    from fusion_bundle_export.export_picks import profile_pick
    assert profile_pick(_profile(), "profile") == {"kind": "profile", "sketch_index": 5, "point_cm": [102.0, 201.5, 300.0],
                                                   "area_cm2": 3.0, "role": "profile"}


def test_a_failing_pick_goes_to_unreadable_and_keeps_the_others():
    line, arc, text = _sketch_with_curves(3)
    stranger = fx.line((9, 9, 9), (8, 8, 8))
    stranger.parentSketch = arc.parentSketch
    stranger.worldGeometry = arc.worldGeometry
    b = fx.body("B")
    feature = fx.Obj("SplitBodyFeature", splitBodies=fx.Coll([b]), splittingTool=stranger)
    picks, unreadable = read_picks(feature, [("splitBodies", "bodies"), ("splittingTool", "tool")])
    assert [p["kind"] for p in picks] == ["body"]
    assert unreadable == ["SketchLine"]
