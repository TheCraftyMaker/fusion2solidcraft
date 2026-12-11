import hashlib
import json
import zipfile

import pytest

from fusion_bundle_export.zipwriter import BundleWriter

FIELDS = {
    "root_design_id": "d1",
    "fusion_version": "2707.1.23",
    "addin_version": "0.1.0",
    "exported_at": "2026-12-09T10:00:00Z",
    "design": {"name": "Body", "lineage_urn": None, "version": 13},
}


def test_finish_writes_temp_then_renames(tmp_path):
    final = tmp_path / "out.fusion-bundle"
    writer = BundleWriter(str(final))
    writer.add_json("designs/d1/timeline.json", {"items": []})
    assert not final.exists()
    assert writer.finish(True, FIELDS) == str(final)
    assert final.exists()
    assert not (tmp_path / "out.fusion-bundle.tmp").exists()


def test_manifest_has_sha256_per_member(tmp_path):
    final = tmp_path / "out.fusion-bundle"
    writer = BundleWriter(str(final))
    writer.add_json("designs/d1/timeline.json", {"items": []})
    writer.add_bytes("export.step", b"ISO-10303-21;")
    writer.finish(True, FIELDS)
    with zipfile.ZipFile(final) as z:
        manifest = json.loads(z.read("manifest.json"))
        by_path = {m["path"]: m for m in manifest["members"]}
        assert set(by_path) == {"designs/d1/timeline.json", "export.step"}
        for path, entry in by_path.items():
            data = z.read(path)
            assert entry["sha256"] == hashlib.sha256(data).hexdigest()
            assert entry["size"] == len(data)
    assert manifest["format"] == "fusion-bundle/1"
    assert manifest["units"] == {"length": "cm", "angle": "rad"}


def test_incomplete_flag(tmp_path):
    final = tmp_path / "out.fusion-bundle"
    writer = BundleWriter(str(final))
    writer.finish(False, FIELDS)
    with zipfile.ZipFile(final) as z:
        assert json.loads(z.read("manifest.json"))["complete"] is False


def test_rejects_duplicate_and_unsafe_member_names(tmp_path):
    writer = BundleWriter(str(tmp_path / "out.fusion-bundle"))
    writer.add_bytes("a.bin", b"1")
    for name in ("a.bin", "../x", "/x", "a" + chr(92) + "b","manifest.json"):
        with pytest.raises(ValueError):
            writer.add_bytes(name, b"2")


def test_abort_removes_temp_file(tmp_path):
    final = tmp_path / "out.fusion-bundle"
    writer = BundleWriter(str(final))
    writer.add_bytes("a.bin", b"1")
    writer.abort()
    assert not final.exists()
    assert list(tmp_path.iterdir()) == []


def test_finish_failure_leaves_no_files(tmp_path):
    writer = BundleWriter(str(tmp_path / "out.fusion-bundle"))
    writer.add_bytes("a.bin", b"1")
    with pytest.raises(TypeError):
        writer.finish(True, dict(FIELDS, bad=object()))
    assert list(tmp_path.iterdir()) == []


def test_member_over_the_limit_is_refused_with_its_name(tmp_path):
    from fusion_bundle_export.zipwriter import BundleLimitError
    writer = BundleWriter(str(tmp_path / "o.fusion-bundle"), max_member=10)
    writer.add_bytes("designs/d1/results/1.step", b"x" * 10)
    with pytest.raises(BundleLimitError) as err:
        writer.add_bytes("designs/d1/results/2.step", b"x" * 11)
    assert "designs/d1/results/2.step" in str(err.value) and "10 bytes" in str(err.value)
    assert "designs/d1/results/2.step" not in writer._members


def test_expanded_size_limit(tmp_path):
    from fusion_bundle_export.zipwriter import BundleLimitError
    writer = BundleWriter(str(tmp_path / "o.fusion-bundle"), max_expanded=20)
    writer.add_bytes("a", b"x" * 12)
    with pytest.raises(BundleLimitError) as err:
        writer.add_bytes("b", b"x" * 12)
    assert "b" in str(err.value) and "20 bytes" in str(err.value)


def test_member_count_limit_includes_the_manifest(tmp_path):
    from fusion_bundle_export.zipwriter import BundleLimitError
    writer = BundleWriter(str(tmp_path / "o.fusion-bundle"), max_members=3)
    writer.add_bytes("a", b"1")
    writer.add_bytes("b", b"1")
    with pytest.raises(BundleLimitError) as err:
        writer.add_bytes("c", b"1")
    assert "3 members" in str(err.value) and "c" in str(err.value)


def test_default_limits_match_the_reader():
    from fusion2solidcraft import bundle
    from fusion_bundle_export import zipwriter
    assert (zipwriter.MAX_MEMBER, zipwriter.MAX_EXPANDED, zipwriter.MAX_MEMBERS) == (
        bundle.MAX_MEMBER, bundle.MAX_EXPANDED, bundle.MAX_MEMBERS)


def test_export_file_leaves_no_file_when_a_limit_is_hit(tmp_path, monkeypatch):
    import fusion_sketch as fs
    import fusion_rollback as fr
    from fusion_bundle_export import export, zipwriter
    monkeypatch.setattr(zipwriter, "MAX_MEMBERS", 3)
    design = fr.open_design([("S1", fs.sketch()), ("S2", fs.sketch())])
    with pytest.raises(zipwriter.BundleLimitError):
        export.export_file(design, str(tmp_path / "x.fusion-bundle"), lambda *a: True)
    assert list(tmp_path.iterdir()) == []


def test_ui_shows_the_limit_error():
    import inspect
    from fusion_bundle_export import ui
    assert "BundleLimitError" in inspect.getsource(ui._run_export)
