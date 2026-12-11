"""F2S_ALLOW_BROKEN=1 lets the export entry point write a design with a broken item, so fixtures can hold one."""
import pytest

import fusion as fx

import fusion_sketch as fs
from fusion2solidcraft.bundle import BundleRefused, load_bundle
from fusion_bundle_export.export import UnhealthyDesign, export_file


def broken_design():
    return fx.FakeDesign([
        fx.timeline_item("Sketch1", fs.sketch("Sketch1")),
        fx.timeline_item("Extrude1", fx.Obj("ExtrudeFeature"), state=2, message="Profile sketch is missing"),
    ])


@pytest.mark.parametrize("value", [None, "", "0", "true"])
def test_gate_still_refuses_without_the_flag(tmp_path, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("F2S_ALLOW_BROKEN", raising=False)
    else:
        monkeypatch.setenv("F2S_ALLOW_BROKEN", value)
    with pytest.raises(UnhealthyDesign) as err:
        export_file(broken_design(), str(tmp_path / "x.fusion-bundle"), lambda *a: True)
    assert "Extrude1  error  Profile sketch is missing" in str(err.value)
    assert list(tmp_path.iterdir()) == []


def test_flag_writes_the_bundle_and_the_converter_refuses_it(tmp_path, monkeypatch):
    monkeypatch.setenv("F2S_ALLOW_BROKEN", "1")
    path = tmp_path / "broken.fusion-bundle"
    assert export_file(broken_design(), str(path), lambda *a: True) is True
    with pytest.raises(BundleRefused) as err:
        load_bundle(str(path))
    assert err.value.code == "fusion/bundle.unhealthy"
    assert [(i.index, i.name, i.health) for i in err.value.items] == [(1, "Extrude1", "error")]
