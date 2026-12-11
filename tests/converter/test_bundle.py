import json
from pathlib import Path

import pytest

from fusion2solidcraft.bundle import BrokenItem, BundleRefused, broken_message, load_bundle
from bundle_members import good_members, timeline_item, write_bundle, write_raw_zip


GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "broken_message.txt"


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
