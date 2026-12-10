"""Fusion runs FusionBundleExport.py as a script. Its modules must live under a name that no other add-in uses."""
import runpy
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "addin" / "FusionBundleExport" / "FusionBundleExport.py"


def test_the_entry_script_loads_with_run_and_stop():
    namespace = runpy.run_path(str(SCRIPT), run_name="FusionBundleExport")
    assert callable(namespace["run"]) and callable(namespace["stop"])


def test_the_add_in_does_not_use_the_top_level_name_lib(monkeypatch):
    monkeypatch.delitem(sys.modules, "lib", raising=False)
    runpy.run_path(str(SCRIPT), run_name="FusionBundleExport")
    assert "lib" not in sys.modules
    assert not (SCRIPT.parent / "lib").exists()
