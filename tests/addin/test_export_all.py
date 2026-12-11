import json
import zipfile

import fusion as fx

import fusion_sketch as fs
from fusion2solidcraft.bundle import load_bundle
from fusion_bundle_export.common import member
from fusion_bundle_export.export_components import read_components
from fusion_bundle_export.export_params import read_parameters
from fusion_bundle_export.export import export_design, export_file
from fusion_bundle_export.zipwriter import BundleWriter
from export_designs import three_item_design


def test_timeline_json():
    w = fx.FakeWriter()
    export_design(three_item_design(), w, lambda *a: True)
    items = w.members[member("timeline.json")]["items"]
    assert items[0] == {"index": 0, "name": "Sketch1", "type": "Sketch", "health": "ok", "health_message": "",
                        "suppressed": False, "group": None}
    assert (items[1]["type"], items[1]["group"]) == ("Extrude", None)
    assert items[2] == {"index": 2, "name": "Fillet1", "type": "Fillet", "health": "ok", "health_message": "",
                        "suppressed": True, "group": "G1"}


def test_parameters_owner_and_role():
    ext = fx.Obj("ExtrudeFeature")
    design = fx.FakeDesign(
        [fx.timeline_item("Sketch1", fs.sketch()), fx.timeline_item("Extrude1", ext)],
        params=[fx.UserParam("body_wall_thickness", "2 mm", 0.2, "mm"),
                fx.Param("d2", "body_wall_thickness * 5", 1.0, "mm", createdBy=ext, role="AlongDistance")],
    )
    params = read_parameters(design)["parameters"]
    assert params[0] == {"name": "body_wall_thickness", "kind": "user", "expression": "2 mm", "value": 0.2,
                         "unit": "mm", "owner": None, "role": None}
    assert (params[1]["kind"], params[1]["owner"], params[1]["role"]) == ("model", 1, "AlongDistance")


def test_components_transforms():
    body = fx.Obj("BRepBody", name="Body1", entityToken="native", isLightBulbOn=True, isVisible=True)
    proxy = fx.Obj("BRepBody", name="Body1", entityToken="proxy", nativeObject=body, isLightBulbOn=True, isVisible=True)
    comp = fx.Obj("Component", id="c1", name="Supports", bRepBodies=fx.Coll([proxy]))
    root = fx.Obj("Component", id="c0", name="Body", bRepBodies=fx.Coll([]))
    occ1 = fx.Obj("Occurrence", fullPathName="Supports:1", component=comp, assemblyContext=None,
                  transform2=fx.Matrix(1, 2, 3), isLightBulbOn=True, isVisible=True)
    occ2 = fx.Obj("Occurrence", fullPathName="Window:1", component=comp, assemblyContext=occ1,
                  transform2=fx.Matrix(4, 5, 6), isLightBulbOn=True, isVisible=True)
    data = read_components(fx.FakeDesign([], components=[root, comp], occurrences=[occ1, occ2]))
    assert data["components"][1] == {"id": "c1", "name": "Supports", "bodies": [
        {"token": "native", "name": "Body1", "visible": True, "is_visible": True}]}
    assert [(o["name"], o["parent"], o["transform"][3], o["transform"][11]) for o in data["occurrences"]] == [
        ("Supports:1", None, 1, 3), ("Window:1", "Supports:1", 4, 6)]


def test_components_record_visibility_of_bodies_and_occurrences():
    shown = fx.Obj("BRepBody", name="Plate", isLightBulbOn=True, isVisible=True)
    hidden = fx.Obj("BRepBody", name="Chassis", isLightBulbOn=False, isVisible=False)
    root = fx.Obj("Component", id="c0", name="Body", bRepBodies=fx.Coll([shown, hidden]))
    occ = fx.Obj("Occurrence", fullPathName="Window:1", component=root, assemblyContext=None,
                 transform2=fx.Matrix(), isLightBulbOn=True, isVisible=False)
    data = read_components(fx.FakeDesign([], components=[root], occurrences=[occ]))
    assert [(b["name"], b["visible"], b["is_visible"]) for b in data["components"][0]["bodies"]] == [
        ("Plate", True, True), ("Chassis", False, False)]
    assert (data["occurrences"][0]["visible"], data["occurrences"][0]["is_visible"]) == (True, False)


def test_stop_marks_incomplete(tmp_path):
    design = three_item_design()
    calls = []

    def progress(done, total, label):
        calls.append(done)
        return done < 2

    path = str(tmp_path / "s.fusion-bundle")
    assert export_file(design, path, progress) is False
    manifest = json.loads(zipfile.ZipFile(path).read("manifest.json"))
    assert manifest["complete"] is False
    assert calls == [0, 1, 2]


def test_complete_bundle_loads_back(tmp_path):
    design = three_item_design()
    design.allParameters = fx.Coll([fx.UserParam("p", "1 mm", 0.1, "mm")])
    path = str(tmp_path / "ok.fusion-bundle")

    writer = BundleWriter(path)
    assert export_design(design, writer, lambda *a: True, "2707") is True
    bundle = load_bundle(path)
    assert [t.name for t in bundle.timeline] == ["Sketch1", "Extrude1", "Fillet1"]
    assert bundle.sketch(0)["name"] == "Sketch1"
    assert bundle.parameters()[0]["name"] == "p"
    assert bundle.manifest["fusion_version"] == "2707"
