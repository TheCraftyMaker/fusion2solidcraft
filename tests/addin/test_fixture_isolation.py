"""export_all.py loads the runner, the support module, the fixtures and the add-in from its own worktree.

Each test builds small worktrees in a temporary folder, with the real runner and support files and a stub add-in. A second
worktree is already on sys.path, with its modules loaded, the way a long-lived Fusion process keeps an earlier run."""
import importlib.abc
import importlib.util
import runpy
import shutil
import sys
import types
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
PROBE = '''import _runner as r
import _support as s
import make_helper


def run(_context):
    print("|".join([r.__file__, s.__file__, make_helper.__file__, r._load_addin_export().__file__]))
    if %s:
        raise ValueError("fixture failed")
'''


def make_worktree(root, fails=False):
    scripts = root / "tests" / "fixtures" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(FIXTURES / "export_all.py", scripts.parent / "export_all.py")
    for name in ("_runner.py", "_support.py"):
        shutil.copy(FIXTURES / "scripts" / name, scripts / name)
    (scripts / "make_helper.py").write_text("")
    (scripts / "make_probe.py").write_text(PROBE % fails)
    package = root / "addin" / "FusionBundleExport" / "fusion_bundle_export"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "export.py").write_text("")
    return root


def addin_of(root):
    return str(root / "addin" / "FusionBundleExport")


def scripts_of(root):
    return str(root / "tests" / "fixtures" / "scripts")


@pytest.fixture(autouse=True)
def fake_adsk(monkeypatch):
    adsk = types.ModuleType("adsk")
    for name in ("core", "fusion"):
        sub = types.ModuleType("adsk." + name)
        setattr(adsk, name, sub)
        monkeypatch.setitem(sys.modules, "adsk." + name, sub)
    monkeypatch.setitem(sys.modules, "adsk", adsk)


@pytest.fixture
def isolated(monkeypatch):
    """Puts sys.path and sys.modules back after the test, whatever the test did to them."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    saved = dict(sys.modules)
    yield
    sys.modules.clear()
    sys.modules.update(saved)


def load_in_fusion_style(root):
    """What an earlier run leaves behind: the scripts and add-in folders on sys.path and their modules loaded."""
    sys.path[:0] = [scripts_of(root), addin_of(root)]
    for name in ("_runner", "_support", "make_helper", "fusion_bundle_export", "fusion_bundle_export.export"):
        sys.modules.pop(name, None)
    import _runner
    import _support
    import make_helper
    import fusion_bundle_export.export
    return {name: sys.modules[name] for name in ("_runner", "_support", "make_helper", "fusion_bundle_export")}


def run_main(root, only=("probe",)):
    module = runpy.run_path(str(root / "tests" / "fixtures" / "export_all.py"), run_name="export_all")
    module["main"](list(only))


def test_uses_own_worktree_when_another_is_loaded(tmp_path, isolated, capsys):
    mine = make_worktree(tmp_path / "mine")
    other = make_worktree(tmp_path / "other")
    loaded = load_in_fusion_style(other)
    run_main(mine)
    files = capsys.readouterr().out.strip().split("|")
    assert [Path(f).parent for f in files] == [
        Path(scripts_of(mine)), Path(scripts_of(mine)), Path(scripts_of(mine)),
        Path(addin_of(mine)) / "fusion_bundle_export"]
    assert all(sys.modules[name] is module for name, module in loaded.items())


def test_puts_path_and_modules_back(tmp_path, isolated):
    mine = make_worktree(tmp_path / "mine")
    other = make_worktree(tmp_path / "other")
    load_in_fusion_style(other)
    path_before, modules_before = list(sys.path), dict(sys.modules)
    run_main(mine)
    assert sys.path == path_before
    assert sys.modules == modules_before


def test_puts_path_and_modules_back_after_an_exception(tmp_path, isolated):
    mine = make_worktree(tmp_path / "mine", fails=True)
    other = make_worktree(tmp_path / "other")
    load_in_fusion_style(other)
    path_before, modules_before = list(sys.path), dict(sys.modules)
    with pytest.raises(ValueError, match="fixture failed"):
        run_main(mine)
    assert sys.path == path_before
    assert sys.modules == modules_before


def test_leaves_no_trace_when_nothing_was_loaded(tmp_path, isolated):
    mine = make_worktree(tmp_path / "mine")
    for name in ("_runner", "_support", "make_helper", "fusion_bundle_export", "fusion_bundle_export.export"):
        sys.modules.pop(name, None)
    path_before, modules_before = list(sys.path), dict(sys.modules)
    run_main(mine)
    assert sys.path == path_before
    assert sys.modules == modules_before


class Hijack(importlib.abc.MetaPathFinder):
    """Serves one module name from a file of another worktree, ahead of every sys.path entry."""

    def __init__(self, name, path):
        self.name, self.path = name, path

    def find_spec(self, fullname, path, target=None):
        if fullname == self.name:
            return importlib.util.spec_from_file_location(fullname, self.path)
        return None


@pytest.mark.parametrize("name, relative", [
    ("_runner", Path("tests/fixtures/scripts/_runner.py")),
    ("_support", Path("tests/fixtures/scripts/_support.py")),
    ("fusion_bundle_export", Path("addin/FusionBundleExport/fusion_bundle_export/__init__.py")),
])
def test_stops_when_a_module_comes_from_another_folder(tmp_path, isolated, monkeypatch, name, relative):
    mine = make_worktree(tmp_path / "mine")
    other = make_worktree(tmp_path / "other")
    monkeypatch.setattr(sys, "meta_path", [Hijack(name, str(other / relative))] + sys.meta_path)
    path_before, modules_before = list(sys.path), dict(sys.modules)
    with pytest.raises(RuntimeError, match="another folder") as err:
        run_main(mine)
    assert name in str(err.value)
    assert sys.path == path_before
    assert sys.modules == modules_before
