import json
from pathlib import Path

import pytest

import fusion as fx

import fusion_sketch as fs
import fusion_rollback as fr
from fusion2solidcraft.bundle import validate
from fusion_bundle_export import export_results
from fusion_bundle_export.export_features import export_features
from fusion_bundle_export.export_results import body_record, export_results as run_results

SCHEMA = Path(__file__).resolve().parents[2] / "converter" / "fusion2solidcraft" / "schema" / "result.schema.json"


@pytest.fixture
def step(monkeypatch):
    holder = []

    def make():
        holder.append(fx.FakeStepExporter())
        return holder[0]

    monkeypatch.setattr(export_results, "new_step_exporter", make)
    return holder


def extrude(bodies):
    return fr.RolledFeature("ExtrudeFeature", gates={"bodies": "after"}, bodies=fx.Coll(bodies))


def test_body_record_fields_and_flat_bbox():
    box = fx.bounding_box((0, 1, 2), (3, 4, 5))
    native = fx.body("Body1", "Supports", faces=10, edges=24, volume=2.5, area=11.0, boundingBox=box)
    proxy = fx.body("Body1", "Supports", faces=10, edges=24, volume=2.5, area=11.0, boundingBox=box,
                    nativeObject=native)
    assert body_record(proxy) == {"token": native.entityToken, "name": "Body1", "component": "Supports", "faces": 10,
                                  "edges": 24, "volume_cm3": 2.5, "area_cm2": 11.0, "bbox_cm": [0, 1, 2, 3, 4, 5]}


def test_result_written_only_for_body_features(step):
    b = fx.body("Body1")
    design = fr.open_design([("Sketch1", fs.sketch()), ("Extrude1", extrude([b]))])
    writer = fx.FakeWriter()
    assert run_results(design, writer, lambda *a: True) is True
    assert "designs/root/results/0.json" not in writer.members
    rec = writer.members["designs/root/results/1.json"]
    assert validate(rec, json.loads(SCHEMA.read_text(encoding="utf-8"))) == []
    assert rec["bodies"][0]["name"] == "Body1"
    assert design.timeline.markerPosition == 2


def test_feature_without_bodies_gets_no_result(step):
    design = fr.open_design([("Remove1", fx.Obj("RemoveFeature", bodies=fx.Coll([])))])
    writer = fx.FakeWriter()
    run_results(design, writer, lambda *a: True)
    assert writer.members == {} and step == []


def test_result_step_has_changed_bodies_only(step):
    a, b, c = fx.body("A"), fx.body("B"), fx.body("C")
    design = fr.open_design([("Split1", fx.Obj("SplitBodyFeature", bodies=fx.Coll([a, b]))),
                             ("Extrude1", extrude([c]))])
    writer = fx.FakeWriter()
    run_results(design, writer, lambda *a: True)
    assert writer.members["designs/root/results/0.step"] == b"STEP:A,B"
    assert writer.members["designs/root/results/1.step"] == b"STEP:C"
    assert step[0].calls == [["A", "B"], ["C"]]
    assert step[0].closed is True


def test_scratch_document_closes_when_the_export_fails(step, monkeypatch):
    design = fr.open_design([("Extrude1", extrude([fx.body()]))])

    def boom(self, bodies):
        raise RuntimeError("export failed")

    monkeypatch.setattr(fx.FakeStepExporter, "export", boom)
    with pytest.raises(RuntimeError):
        run_results(design, fx.FakeWriter(), lambda *a: True)
    assert step[0].closed is True
    assert design.timeline.markerPosition == 1


class MarkerComponent:
    """A component whose bodies depend on the marker: the derived body shows up after item 0."""

    def __init__(self, timeline, name, before, after):
        self.timeline, self.name, self._before, self._after = timeline, name, before, after

    @property
    def bRepBodies(self):
        return fx.Coll(self._after if self.timeline.markerPosition >= 1 else self._before)


def test_derive_writes_final_step(step):
    chassis = fx.body("Chassis", "Body")
    source = fx.Obj("Design", rootComponent=fx.Obj("Component", name="Chassis"), exportManager=fx.FakeExportManager())
    derive = fr.RolledFeature("DeriveFeature", gates={"bodies": "after"}, bodies=fx.Coll([]), sourceDesign=source,
                              isPlaceObjectsAtOrigin=True, transform=fx.Matrix(1, 2, 3),
                              documentReference=fx.Obj("DocumentReference",
                                                       dataFile=fx.Obj("DataFile", id="urn:adsk:abc", name="Chassis",
                                                                       versionNumber=26)))
    design = fr.open_design([("Derived from Chassis v26", derive), ("Extrude1", extrude([fx.body("B2")]))])
    comp = MarkerComponent(design.timeline, "Body", [], [chassis])
    design.allComponents = fx.Coll([comp])
    writer = fx.FakeWriter()
    assert export_features(design, writer, lambda *a: True) is True
    assert writer.members["derived/urn_adsk_abc/final.step"] == b"SOURCE-STEP"
    props = writer.members["designs/root/features/0.json"]["properties"]
    assert props["bodies"] == [{"token": chassis.entityToken, "name": "Chassis", "component": "Body"}]
    assert props["transform"][3] == 1 and props["transform"][11] == 3
    assert props["source"] == {"design_id": "urn_adsk_abc", "name": "Chassis", "version": 26,
                               "step": "derived/urn_adsk_abc/final.step"}
    assert design.timeline.markerPosition == 2
    run_results(design, writer, lambda *a: True)
    assert "designs/root/results/0.json" not in writer.members


def test_full_export_loads_without_a_test_helper(tmp_path, step):
    from fusion2solidcraft.bundle import load_bundle
    from fusion_bundle_export.export import export_design
    from fusion_bundle_export.zipwriter import BundleWriter
    design = fr.open_design([("Sketch1", fs.sketch()), ("Extrude1", extrude([fx.body("B")]))])
    path = str(tmp_path / "full.fusion-bundle")
    assert export_design(design, BundleWriter(path), lambda *a: True, "2707") is True
    bundle = load_bundle(path)
    assert bundle.manifest["complete"] is True
    assert design.timeline.markerPosition == 2


def test_export_step_is_written_with_the_marker_at_the_end(step):
    design = fr.open_design([("Sketch1", fs.sketch())], marker=0)
    writer = fx.FakeWriter()
    assert export_results.export_final(design, writer, lambda *a: True) is True
    assert writer.members["export.step"] == b"SOURCE-STEP"
    assert design.timeline.moves == [1, 0]


def test_linked_feature_result_holds_the_bodies_of_the_linked_feature(step):
    window = fx.body("Window", "Window", boundingBox=fx.bounding_box((0, 0, 0), (2, 3, 4)))
    linked = fr.linked_feature(bodies=fx.Coll([window]))
    design = fr.open_design([("Extrude42", fr.linked_item("Extrude42", [linked]))])
    writer = fx.FakeWriter()
    assert run_results(design, writer, lambda *a: True) is True
    rec = writer.members["designs/root/results/0.json"]
    assert validate(rec, json.loads(SCHEMA.read_text(encoding="utf-8"))) == []
    assert [(b["name"], b["component"], b["bbox_cm"]) for b in rec["bodies"]] == [("Window", "Window", [0, 0, 0, 2, 3, 4])]
    assert writer.members["designs/root/results/0.step"] == b"STEP:Window"
    assert design.timeline.markerPosition == 1


def test_linked_feature_result_is_read_with_the_marker_after_the_linked_feature(step):
    window = fx.body("Window", "Window")
    linked = fr.RolledFeature("ExtrudeFeature", gates={"bodies": "after"}, bodies=fx.Coll([window]), name="Extrude16",
                              parentComponent=fx.Obj("Component", name="Window"), healthState=0,
                              errorOrWarningMessage="", timelineObject=fx.Obj("TimelineObject", index=0))
    design = fr.open_design([("Extrude16", linked), ("Extrude42", fr.linked_item("Extrude42", [linked]))])
    writer = fx.FakeWriter()
    run_results(design, writer, lambda *a: True)
    assert "designs/root/results/1.json" in writer.members
    assert [b["name"] for b in writer.members["designs/root/results/1.json"]["bodies"]] == ["Window"]
