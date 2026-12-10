import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from fusion2solidcraft.bundle import BrokenItem, BundleRefused, broken_message, load_bundle
from fusion_bundle_export.zipwriter import BundleWriter

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "broken_message.txt"
MIB = 1024 * 1024

FIELDS = {
    "root_design_id": "d1",
    "fusion_version": "2707.1.23",
    "addin_version": "0.1.0",
    "exported_at": "2026-12-09T10:00:00Z",
    "design": {"name": "Body", "lineage_urn": None, "version": 13},
}


def timeline_item(index, name="Sketch1", health="ok", message=""):
    return {"index": index, "name": name, "type": "Sketch", "health": health, "health_message": message,
            "suppressed": False, "group": None}


def good_members(items=None):
    items = items if items is not None else [timeline_item(0)]
    return {
        "designs/d1/timeline.json": {"items": items},
        "designs/d1/features/1.json": {"index": 1, "name": "Extrude1", "type": "Extrude",
                                         "properties": {"operation": "NewBody", "extent_type": "OneSide", "extent_one": None},
                                       "picks": [{"kind": "body", "token": "t1", "name": "Body1", "component": "Body"}]},
        "designs/d1/sketches/0.json": {"index": 0, "name": "Sketch1", "plane": {"type": "ConstructionPlane", "name": "XY"},
                                       "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], "curves": [],
                                       "points": [], "constraints": [], "dimensions": []},
        "designs/d1/parameters.json": {"parameters": [
            {"name": "detail_depth", "kind": "user", "expression": "1 mm", "value": 0.1, "unit": "mm",
             "owner": None, "role": None}]},
        "designs/d1/components.json": {"components": [{"id": "c1", "name": "Body"}], "occurrences": []},
        "designs/d1/results/1.json": {"index": 1, "bodies": [
            {"token": "t1", "name": "Body1", "component": "Body", "faces": 6, "edges": 12, "volume_cm3": 1.0,
             "area_cm2": 6.0, "bbox_cm": [0, 0, 0, 1, 1, 1]}]},
        "designs/d1/results/1.step": b"STEP-1",
        "export.step": b"STEP-ALL",
        "derived/d0/final.step": b"STEP-D0",
    }


def write_bundle(path, members, complete=True, items=None):
    writer = BundleWriter(str(path))
    for name, content in members.items():
        if isinstance(content, bytes):
            writer.add_bytes(name, content)
        else:
            writer.add_json(name, content)
    return writer.finish(complete, FIELDS)


def write_raw_zip(path, members, manifest_members=None, manifest_extra=None):
    """Write a zip by hand so a test can break one rule of the format."""
    manifest = dict(FIELDS, format="fusion-bundle/1", complete=True, units={"length": "cm", "angle": "rad"},
                    members=[{"path": n, "sha256": hashlib.sha256(d).hexdigest(), "size": len(d)}
                             for n, d in (manifest_members or members).items()])
    manifest.update(manifest_extra or {})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest))
        for name, data in members.items():
            z.writestr(name, data)
    return str(path)


def test_load_reads_members(tmp_path):
    bundle = load_bundle(write_bundle(tmp_path / "a.fusion-bundle", good_members()))
    assert bundle.manifest["format"] == "fusion-bundle/1"
    assert bundle.design_id == "d1"
    assert [(t.index, t.name, t.type, t.health, t.suppressed, t.group) for t in bundle.timeline] == [
        (0, "Sketch1", "Sketch", "ok", False, None)]
    assert bundle.feature(1)["name"] == "Extrude1"
    assert bundle.sketch(0)["name"] == "Sketch1"
    assert bundle.parameters()[0]["name"] == "detail_depth"
    assert bundle.components()["components"][0]["id"] == "c1"
    assert bundle.result(1)["bodies"][0]["token"] == "t1"
    assert bundle.result(2) is None
    assert bundle.result_step(1) == b"STEP-1"
    assert bundle.result_step(2) is None
    assert bundle.export_step() == b"STEP-ALL"
    assert bundle.derived_step("d0") == b"STEP-D0"


def test_load_accepts_both_extensions(tmp_path):
    for ext in (".fusion-bundle", ".fusionbundle"):
        path = write_bundle(tmp_path / ("a" + ext), good_members())
        assert load_bundle(path).design_id == "d1"


def test_load_refuses_incomplete(tmp_path):
    path = write_bundle(tmp_path / "a.fusion-bundle", good_members(), complete=False)
    with pytest.raises(BundleRefused) as err:
        load_bundle(path)
    assert err.value.code == "fusion/bundle.incomplete"


def test_load_refuses_unhealthy(tmp_path):
    items = [timeline_item(186), timeline_item(187, "Extrude42", "error", "Profile sketch is missing")]
    path = write_bundle(tmp_path / "a.fusion-bundle", good_members(items))
    with pytest.raises(BundleRefused) as err:
        load_bundle(path)
    assert err.value.code == "fusion/bundle.unhealthy"
    assert err.value.items[0].index == 187
    assert err.value.message == GOLDEN.read_text(encoding="utf-8").rstrip("\n")


def test_broken_message_matches_golden():
    message = broken_message([BrokenItem(187, "Extrude42", "error", "Profile sketch is missing")])
    assert message == GOLDEN.read_text(encoding="utf-8").rstrip("\n")


def test_load_refuses_member_over_32_mib(tmp_path):
    members = {"export.step": b"\0" * (32 * MIB + 1)}
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.limit"


def test_load_refuses_too_many_members(tmp_path):
    members = {"m/%d.bin" % i: b"x" for i in range(4096)}
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.limit"


def test_load_refuses_expanded_size_over_256_mib(tmp_path):
    members = {"m/%d.bin" % i: b"\0" * (29 * MIB) for i in range(9)}
    assert sum(map(len, members.values())) > 256 * MIB
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.limit"


def test_load_accepts_the_limits(tmp_path):
    members = good_members()
    members["big.bin"] = b"\0" * (32 * MIB)
    assert load_bundle(write_bundle(tmp_path / "a.fusion-bundle", members)).design_id == "d1"


def test_load_refuses_bad_sha(tmp_path):
    members = good_members()
    members = {k: (json.dumps(v).encode() if not isinstance(v, bytes) else v) for k, v in members.items()}
    wrong = dict(members, **{"export.step": b"STEP-OTHER"})
    path = write_raw_zip(tmp_path / "a.fusion-bundle", wrong, manifest_members=members)
    with pytest.raises(BundleRefused) as err:
        load_bundle(path)
    assert err.value.code == "bundle.invalid"
    assert "export.step" in err.value.message


def test_load_refuses_wrong_format(tmp_path):
    members = {"export.step": b"x"}
    path = write_raw_zip(tmp_path / "a.fusion-bundle", members, manifest_extra={"format": "fusion-bundle/2"})
    with pytest.raises(BundleRefused) as err:
        load_bundle(path)
    assert err.value.code == "bundle.format"


def test_load_refuses_member_that_breaks_its_schema(tmp_path):
    members = {"designs/d1/timeline.json": json.dumps({"items": [{"index": "zero"}]}).encode()}
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_raw_zip(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.invalid"
    assert "designs/d1/timeline.json" in err.value.message


def test_load_refuses_file_that_is_not_a_zip(tmp_path):
    path = tmp_path / "a.fusion-bundle"
    path.write_bytes(b"not a zip")
    with pytest.raises(BundleRefused) as err:
        load_bundle(str(path))
    assert err.value.code == "bundle.invalid"


def test_every_schema_loads_through_the_package_resources():
    from importlib import resources

    from fusion2solidcraft import bundle

    names = ["manifest", "timeline", "feature", "sketch", "parameters", "components", "result"]
    for name in names:
        assert resources.files("fusion2solidcraft").joinpath("schema", name + ".schema.json").is_file()
        assert bundle._load_schema(name)["type"] == "object"


def test_load_refuses_missing_timeline(tmp_path):
    members = good_members()
    del members["designs/d1/timeline.json"]
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_bundle(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.invalid"
    assert "timeline.json" in err.value.message


def test_load_refuses_missing_export_step(tmp_path):
    members = good_members()
    del members["export.step"]
    with pytest.raises(BundleRefused) as err:
        load_bundle(write_bundle(tmp_path / "a.fusion-bundle", members))
    assert err.value.code == "bundle.invalid"
    assert "export.step" in err.value.message
