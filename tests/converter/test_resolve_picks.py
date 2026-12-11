import pytest

from fusion2solidcraft.context import BodyMap, FeatureContext
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.convert import convert
from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.picks import Unresolved, resolve_body, resolve_edge, resolve_face
from fusion2solidcraft.report import FEATURE_NOT_SUPPORTED, SELECTION_UNRESOLVED, Report
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm, box_topology
from scbundles import timeline_item


def ctx_with(session, bodies=None, index=3):
    return FeatureContext(bundle=None, index=index, feature={}, bodies=bodies or BodyMap(), params=ParamMap([]),
                          session=session)


def boxed_context():
    session = FakeSession({"Body1": box_mm(Box(0, 0, 0, 20, 10, 5))}, {"Body1": box_topology("Body1", Box(0, 0, 0, 20, 10, 5))})
    bodies = BodyMap()
    bodies.bind("t1", "Body1")
    return ctx_with(session, bodies)


def face(point_mm, surface="PlaneSurfaceType", area_mm2=200.0, body="t1"):
    return {"kind": "face", "body_token": body, "point_cm": [c / 10 for c in point_mm], "surface": surface,
            "area_cm2": area_mm2 / 100}


def edge(point_mm, curve="Line3DCurveType", length_mm=20.0, body="t1"):
    return {"kind": "edge", "body_token": body, "point_cm": [c / 10 for c in point_mm], "curve": curve,
            "length_cm": length_mm / 10}


def test_body_map_unique_names_for_same_fusion_name():
    bodies = BodyMap()
    first = bodies.bind("root-token", "Body1", "Body")
    second = bodies.bind("supports-token", "Body1", "Supports")
    assert first == "Body1"
    assert second != first
    assert bodies.sc_name("root-token") == first and bodies.sc_name("supports-token") == second
    bodies.drop("root-token")
    with pytest.raises(KeyError):
        bodies.sc_name("root-token")
    assert bodies.bind("third", "Body1") == "Body1"


def test_body_map_checkpoint_and_restore():
    bodies = BodyMap()
    bodies.bind("a", "A")
    bodies.checkpoint("cp")
    bodies.bind("b", "B")
    bodies.drop("a")
    bodies.restore("cp")
    assert bodies.sc_name("a") == "A" and not bodies.has("b")


def test_face_pick_resolves_to_point_in_mm():
    assert resolve_face(boxed_context(), face([10, 5, 5])) == pytest.approx([10, 5, 5])


def test_face_pick_type_mismatch_is_unresolved():
    ctx = boxed_context()
    topo = ctx.session.topo["Body1"]
    top = next(f for f in topo["faces"] if f["plane_normal"] == [0.0, 0.0, 1.0])
    top.update(surface_type="cylinder", plane_normal=None, cylinder={"origin": [0, 5, 0], "axis": [1, 0, 0], "radius": 5.0})
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([10, 5, 5]))


def test_face_pick_area_mismatch_is_unresolved():
    with pytest.raises(Unresolved) as err:
        resolve_face(boxed_context(), face([10, 5, 5], area_mm2=150.0))
    assert "area" in err.value.reason


def test_face_pick_off_every_face_is_unresolved():
    with pytest.raises(Unresolved):
        resolve_face(boxed_context(), face([10, 5, 7]))


def test_face_pick_of_unknown_body_is_unresolved():
    with pytest.raises(Unresolved):
        resolve_face(boxed_context(), face([10, 5, 5], body="nobody"))


def test_edge_pick_resolves_and_checks_length():
    ctx = boxed_context()
    assert resolve_edge(ctx, edge([10, 0, 5])) == pytest.approx([10, 0, 5])
    with pytest.raises(Unresolved):
        resolve_edge(ctx, edge([10, 0, 5], length_mm=19.0))
    with pytest.raises(Unresolved):
        resolve_edge(ctx, edge([10, 0, 5], curve="Arc3DCurveType"))


def test_edge_pick_skips_cylinder_seams():
    seam = {"index": 0, "name": "F1:side", "start": [5, 0, 0], "end": [5, 0, 10], "mid": [5, 0, 5], "length": 10.0}
    session = FakeSession({"Cyl": {}}, {"Cyl": {"faces": [], "edges": [seam]}})
    bodies = BodyMap()
    bodies.bind("t1", "Cyl")
    with pytest.raises(Unresolved):
        resolve_edge(ctx_with(session, bodies), edge([5, 0, 5], length_mm=10.0))


def test_body_pick_by_token_then_by_component_and_name():
    bodies = BodyMap()
    bodies.bind("t1", "Body1", "Body")
    bodies.bind("derived", "Chassis", "Body")
    ctx = ctx_with(FakeSession(), bodies)
    assert resolve_body(ctx, {"kind": "body", "token": "t1", "name": "Body1", "component": "Body"}) == "Body1"
    assert resolve_body(ctx, {"kind": "body", "token": "other", "name": "Chassis", "component": "Body"}) == "Chassis"
    with pytest.raises(Unresolved):
        resolve_body(ctx, {"kind": "body", "token": "x", "name": "Chassis", "component": "Window"})


def test_face_pick_type_mismatch(make_bundle, monkeypatch):
    """A pick that says plane where SolidCraft has a cylinder: selection.unresolved, then the fallback."""
    timeline = [timeline_item(0, "Base1", "Mystery"), timeline_item(1, "Pull1", "OffsetFaces")]
    first = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))
    after = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 6))
    path = make_bundle(
        timeline,
        features={0: {"index": 0, "name": "Base1", "type": "Mystery", "properties": {}, "picks": []},
                  1: {"index": 1, "name": "Pull1", "type": "OffsetFaces",
                      "properties": {"distance": {"expression": "1 mm", "value": 0.1}},
                      "picks": [face([10, 5, 5])]}},
        results={0: [first], 1: [after]},
        steps={0: b"STEP-0", 1: b"STEP-1"},
    )
    session = FakeSession()
    session.step_bodies = {b"STEP-0": [box_mm(Box(0, 0, 0, 20, 10, 5))], b"STEP-1": [box_mm(Box(0, 0, 0, 20, 10, 6))],
                           b"STEP-ALL": [box_mm(Box(0, 0, 0, 20, 10, 6))]}
    cylinder = box_topology("Body1", Box(0, 0, 0, 20, 10, 5))
    for f in cylinder["faces"]:
        f.update(surface_type="cylinder", plane_normal=None, cylinder={"origin": [10, 5, 0], "axis": [0, 0, 1],
                                                                          "radius": 5.0})
    session.topo["Body1"] = cylinder

    def pull(ctx):
        return [{"command": "solid.offset_face", "params": {"faces": [resolve_face(ctx, ctx.feature["picks"][0])]}}]

    monkeypatch.setitem(MAPPERS, "OffsetFaces", pull)
    report = Report()
    convert(load_bundle(path), session, report, lambda *a: None)
    item = report.items[1]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [SELECTION_UNRESOLVED]
    assert ("remove_bodies", ["Body1"]) in session.log
    assert session.calls("import_step")[1][1:] == (b"STEP-1", ["Body1"])
    assert report.items[0]["losses"][0].code == FEATURE_NOT_SUPPORTED
