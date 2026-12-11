import sys
import types

import pytest

import fusion as fx
import fusion_rollback as fr


class FakeDoc:
    def __init__(self, app, name):
        self.app, self.name, self.activated, self.closed = app, name, 0, False
        self.products = types.SimpleNamespace(itemByProductType=lambda t: FakeDesign())
        self.fail_close = False

    def activate(self):
        self.activated += 1
        self.app.activeDocument = self

    def close(self, save):
        assert save is False
        self.closed = True
        if self.fail_close:
            raise RuntimeError("close failed")


class FakeDesign:
    designType = None

    def __init__(self):
        self.rootComponent = types.SimpleNamespace(bRepBodies=types.SimpleNamespace(
            add=lambda c: types.SimpleNamespace(deleteMe=lambda: None)))
        self.exportManager = fx.FakeExportManager(b"STEP")


@pytest.fixture
def adsk_fakes(monkeypatch):
    app = types.SimpleNamespace(activeDocument=None)
    origin = FakeDoc(app, "origin")
    app.activeDocument = origin
    scratch = FakeDoc(app, "scratch")
    app.documents = types.SimpleNamespace(add=lambda t: (setattr(app, "activeDocument", scratch), scratch)[1])
    core = types.ModuleType("adsk.core")
    core.Application = types.SimpleNamespace(get=lambda: app)
    core.DocumentTypes = types.SimpleNamespace(FusionDesignDocumentType=0)
    fusion = types.ModuleType("adsk.fusion")
    fusion.TemporaryBRepManager = types.SimpleNamespace(get=lambda: types.SimpleNamespace(copy=lambda b: b))
    fusion.Design = types.SimpleNamespace(cast=lambda d: d)
    fusion.DesignTypes = types.SimpleNamespace(DirectDesignType=1)
    pkg = types.ModuleType("adsk")
    pkg.core, pkg.fusion = core, fusion
    for name, mod in (("adsk", pkg), ("adsk.core", core), ("adsk.fusion", fusion)):
        monkeypatch.setitem(sys.modules, name, mod)
    return app, origin, scratch


def test_origin_is_active_again_after_each_scratch_export(adsk_fakes):
    from fusion_bundle_export.export_results import ScratchStepExporter
    app, origin, scratch = adsk_fakes
    exporter = ScratchStepExporter()
    for _ in range(2):
        assert exporter.export([fx.body()]) == b"STEP"
        assert app.activeDocument is origin
    assert scratch.activated == 2


def test_close_activates_the_origin_even_when_close_raises(adsk_fakes):
    from fusion_bundle_export.export_results import ScratchStepExporter
    app, origin, scratch = adsk_fakes
    exporter = ScratchStepExporter()
    exporter.export([fx.body()])
    before = origin.activated
    scratch.fail_close = True
    with pytest.raises(RuntimeError, match="close failed"):
        exporter.close()
    assert origin.activated == before + 1


def test_a_failing_close_does_not_hide_the_export_error(adsk_fakes, monkeypatch):
    from fusion_bundle_export import export_results
    app, origin, scratch = adsk_fakes
    scratch.fail_close = True
    design = fr.open_design([("Extrude1", fx.Obj("ExtrudeFeature", bodies=fx.Coll([fx.body()])))])
    monkeypatch.setattr(fx.FakeExportManager, "execute", lambda self, o: (_ for _ in ()).throw(ValueError("export")))
    monkeypatch.setattr(FakeDesign, "__init__", lambda self: (setattr(self, "rootComponent", types.SimpleNamespace(
        bRepBodies=types.SimpleNamespace(add=lambda c: types.SimpleNamespace(deleteMe=lambda: None)))),
        setattr(self, "exportManager", fx.FakeExportManager()))[0])
    with pytest.raises(ValueError, match="export"):
        export_results.export_results(design, fx.FakeWriter(), lambda *a: True)
    assert scratch.closed is True
