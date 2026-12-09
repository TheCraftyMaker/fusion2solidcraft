import fusion as fx
from lib.export_picks import body_pick, edge_pick, face_pick, read_picks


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
