"""The face tools fixture runs one case at a time and can log each step, so that a Fusion crash names the step."""
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "fixtures" / "scripts"


@pytest.fixture(name="modules")
def fixture_modules(monkeypatch):
    """The fixture script and its step log, loaded with a stand-in for the Fusion API."""
    for name in ("adsk", "adsk.core", "adsk.fusion"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    for name in ("_runner", "_support", "_trace"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.syspath_prepend(str(SCRIPTS))
    script = runpy.run_path(str(SCRIPTS / "make_face_tools.py"), run_name="fixture_face_tools")
    yield SimpleNamespace(script=script, trace=script["t"])
    for name in ("_runner", "_support", "_trace"):
        sys.modules.pop(name, None)


def test_all_cases_run_with_the_parting_drafts_last(modules):
    names = modules.script["selected"](None)
    assert names == ["draft_plane", "scale_uniform", "scale_xyz", "split_plane", "split_line", "replace_face",
                     "parting_one", "parting_all"]


def test_one_case_can_be_picked(modules):
    assert modules.script["selected"]("split_line") == ["split_line"]


def test_unknown_case_is_refused(modules):
    with pytest.raises(ValueError, match="draft_plane"):
        modules.script["selected"]("split")


def test_step_log_is_off_without_the_variable(modules, monkeypatch, tmp_path):
    monkeypatch.delenv("F2S_TRACE", raising=False)
    modules.trace.step("draft: add")
    assert list(tmp_path.iterdir()) == []


def test_step_is_on_disk_before_the_traced_call_runs(modules, monkeypatch, tmp_path):
    log = tmp_path / "steps.log"
    monkeypatch.setenv("F2S_TRACE", str(log))
    seen = []
    owner = SimpleNamespace(close=lambda flag: seen.append(log.read_text(encoding="utf-8")) or flag)
    modules.trace.wrap(owner, "close", "scratch: close")
    assert owner.close(False) is False
    assert seen[0].endswith(" scratch: close\n")


def test_export_is_logged_item_by_item(modules, monkeypatch, tmp_path):
    log = tmp_path / "steps.log"
    monkeypatch.setenv("F2S_TRACE", str(log))

    def export_file(design, path, progress, app_version=""):
        progress(0, 2, "picks: Extrude1")
        progress(1, 2, "results: Draft1")
        return True

    export = SimpleNamespace(export_file=export_file)
    modules.trace.wrap_export_file(export)
    assert export.export_file(None, "x", lambda *a: True, "1") is True
    lines = [line.split(" ", 1)[1] for line in log.read_text(encoding="utf-8").splitlines()]
    assert lines == ["export: start", "export: item 0 picks: Extrude1", "export: item 1 results: Draft1",
                     "export: done"]
