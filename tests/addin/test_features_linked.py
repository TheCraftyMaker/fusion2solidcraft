import fusion as fx
import fusion_sketch as fs
import fusion_rollback as fr
from fusion_bundle_export.export_features import export_features
from feature_support import check_schema, full_extrude


def _linked_design(linked):
    """A Body-side item that reports state 4 and cannot read its own properties, over the linked features."""
    return fr.open_design([("Sketch1", fs.sketch()), ("Extrude42", fr.linked_item("Extrude42", linked))])


def test_linked_feature_reads_properties_and_picks_from_the_linked_feature():
    owner = fx.body("Window", "Window")
    prof = fx.face(owner, point=(1, 2, 3), area=4.0)
    linked = full_extrude(operation=1, isThinExtrude=False, profile=prof, name="Extrude16",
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
    linked = [full_extrude(isThinExtrude=False, name=n, parentComponent=fx.Obj("Component", name=c), healthState=0,
                            errorOrWarningMessage="") for n, c in (("A", "W1"), ("B", "W2"))]
    writer = fx.FakeWriter()
    export_features(_linked_design(linked), writer, lambda *a: True)
    rec = writer.members["designs/root/features/1.json"]
    check_schema(rec)
    assert rec["linked_from"] == [{"name": "A", "component": "W1"}, {"name": "B", "component": "W2"}]


def test_plain_feature_has_no_linked_from():
    writer = fx.FakeWriter()
    design = fr.open_design([("Remove1", fx.Obj("RemoveFeature", itemToRemove=fx.body()))])
    export_features(design, writer, lambda *a: True)
    assert "linked_from" not in writer.members["designs/root/features/0.json"]


def test_linked_feature_is_read_with_the_marker_before_it():
    linked = fr.RolledFeature("ExtrudeFeature", gates={"profile": "before"}, profile=fx.face(fx.body()),
                              name="Extrude16", parentComponent=fx.Obj("Component", name="Window"), healthState=0,
                              errorOrWarningMessage="", operation=3, participantBodies=fx.Coll([]),
                              timelineObject=fx.Obj("TimelineObject", index=0))
    design = fr.open_design([("Extrude16", linked), ("Extrude42", fr.linked_item("Extrude42", [linked]))])
    writer = fx.FakeWriter()
    export_features(design, writer, lambda *a: True)
    assert [p["kind"] for p in writer.members["designs/root/features/1.json"]["picks"]] == ["face"]
    assert design.timeline.markerPosition == 2
