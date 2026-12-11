import json
from pathlib import Path

import pytest

from fusion2solidcraft import cli
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm
from scbundles import extrude_feature, rect_sketch, timeline_item
from sclive import live_step

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "broken_message.txt"


def plate(make_bundle, items=None):
    timeline = items or [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))]}, steps={1: b"STEP-1"})


def fake_open(monkeypatch, session):
    calls = []

    def open_session(connect=False, **kwargs):
        calls.append(dict(kwargs, connect=connect))
        return session

    monkeypatch.setattr(cli, "open_session", open_session)
    return calls


def fake():
    session = FakeSession()

    def extrude(s, params):
        s.bodies[params["body_name"]] = box_mm(Box(0, 0, 0, 20, 10, 5))
        return {"created_bodies": [params["body_name"]]}

    session.effects["solid.extrude"] = extrude
    session.step_bodies = {b"STEP-1": [box_mm(Box(0, 0, 0, 20, 10, 5))], b"STEP-ALL": [box_mm(Box(0, 0, 0, 20, 10, 5))]}
    return session


def test_cli_converts_and_renames_the_temp_file(make_bundle, tmp_path, monkeypatch, capsys):
    session = fake()
    fake_open(monkeypatch, session)
    out = tmp_path / "out.sc"
    assert cli.main(["convert", plate(make_bundle), str(out)]) == 0
    assert out.read_bytes() == b"SC"
    saved = session.calls("save")[0][1]
    assert saved != str(out) and Path(saved).parent == out.parent
    assert not Path(saved).exists()
    printed = capsys.readouterr().out.splitlines()
    assert len([line for line in printed if "Sketch1" in line or "Extrude1" in line]) == 2
    assert session.log[-1] == ("close",)


def test_cli_default_report_path(make_bundle, tmp_path, monkeypatch):
    fake_open(monkeypatch, fake())
    out = tmp_path / "out.sc"
    assert cli.main(["convert", plate(make_bundle), str(out)]) == 0
    data = json.loads((tmp_path / "out.sc.report.json").read_text(encoding="utf-8"))
    assert [i["status"] for i in data["items"]] == ["sketch", "converted"]


def test_cli_report_option(make_bundle, tmp_path, monkeypatch):
    fake_open(monkeypatch, fake())
    report = tmp_path / "custom.json"
    assert cli.main(["convert", plate(make_bundle), str(tmp_path / "out.sc"), "--report", str(report)]) == 0
    assert report.exists() and not (tmp_path / "out.sc.report.json").exists()


def test_cli_connect_flag_passed_to_session(make_bundle, tmp_path, monkeypatch):
    calls = fake_open(monkeypatch, fake())
    cli.main(["convert", plate(make_bundle), str(tmp_path / "out.sc"), "--connect"])
    cli.main(["convert", plate(make_bundle), str(tmp_path / "out2.sc")])
    assert [c["connect"] for c in calls] == [True, False]
    assert str(tmp_path) in calls[0]["allow_paths"]


def test_cli_refused_bundle_exit_2_and_message(make_bundle, tmp_path, monkeypatch, capsys):
    calls = fake_open(monkeypatch, fake())
    broken = timeline_item(187, "Extrude42", "Extrude", health="error")
    broken["health_message"] = "Profile sketch is missing"
    path = plate(make_bundle, [timeline_item(186, "Sketch1", "Sketch"), broken])
    out = tmp_path / "out.sc"
    assert cli.main(["convert", path, str(out)]) == 2
    assert capsys.readouterr().err.strip() == GOLDEN.read_text(encoding="utf-8").rstrip("\n")
    assert not out.exists() and calls == []


def test_server_exit_mid_conversion(make_bundle, tmp_path, monkeypatch, capsys):
    session = fake()
    session.exit_on_batch = 2
    fake_open(monkeypatch, session)
    out = tmp_path / "out.sc"
    assert cli.main(["convert", plate(make_bundle), str(out)]) == 1
    err = capsys.readouterr().err
    assert "timeline item 1 (Extrude1)" in err
    assert "exited" in err
    assert not out.exists()
    assert list(tmp_path.glob("out*.sc")) == []
    assert session.log[-1] == ("close",)


@pytest.mark.solidcraft
def test_live_cli_writes_the_sc_file(make_bundle, solidcraft_cli, tmp_path, capsys):
    export = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))]}, export=export)
    out = tmp_path / "plate.sc"
    assert cli.main(["convert", path, str(out), "--cli", solidcraft_cli]) == 0, capsys.readouterr().err
    assert out.stat().st_size > 0
    assert list(tmp_path.glob("plate.partial-*")) == []
    data = json.loads((tmp_path / "plate.sc.report.json").read_text(encoding="utf-8"))
    assert [i["status"] for i in data["items"]] == ["sketch", "converted"]
    assert data["final_check"]["ok"] is True, data["final_check"]


def test_cli_missing_bundle_exit_1(tmp_path, monkeypatch, capsys):
    calls = fake_open(monkeypatch, fake())
    assert cli.main(["convert", str(tmp_path / "nope.fusion-bundle"), str(tmp_path / "out.sc")]) == 1
    err = capsys.readouterr().err
    assert "nope.fusion-bundle" in err and "Traceback" not in err
    assert calls == []


def test_cli_unexpected_load_error_exit_1(tmp_path, monkeypatch, capsys):
    path = tmp_path / "a.fusion-bundle"
    path.write_bytes(b"x")

    def explode(p):
        raise KeyError("items")

    monkeypatch.setattr(cli, "load_bundle", explode)
    assert cli.main(["convert", str(path), str(tmp_path / "out.sc")]) == 1
    assert "could not be read" in capsys.readouterr().err


def test_cli_summary_names_a_failed_final_compare(make_bundle, tmp_path, monkeypatch, capsys):
    session = fake()
    session.step_bodies[b"STEP-ALL"] = [box_mm(Box(0, 0, 0, 20, 10, 9))]
    fake_open(monkeypatch, session)
    assert cli.main(["convert", plate(make_bundle), str(tmp_path / "out.sc")]) == 0
    summary = capsys.readouterr().out.splitlines()[-1]
    assert "final compare with export.step: differs" in summary


def test_cli_summary_when_no_final_compare_ran(make_bundle, tmp_path, monkeypatch, capsys):
    fake_open(monkeypatch, fake())
    monkeypatch.setattr(cli, "convert", lambda bundle, session, report, progress: None)
    assert cli.main(["convert", plate(make_bundle), str(tmp_path / "out.sc")]) == 0
    out = capsys.readouterr()
    assert "final compare with export.step: not run" in out.out.splitlines()[-1]
    assert "differs" not in out.out + out.err


def test_cli_prints_the_notes_of_the_final_check(make_bundle, tmp_path, monkeypatch, capsys):
    def convert_with_note(bundle, session, report, progress):
        report.final_check = {"ok": True, "reasons": [], "notes": ["hidden in Fusion, not in export.step: Chassis"]}

    fake_open(monkeypatch, fake())
    monkeypatch.setattr(cli, "convert", convert_with_note)
    assert cli.main(["convert", plate(make_bundle), str(tmp_path / "out.sc")]) == 0
    assert "Note: hidden in Fusion, not in export.step: Chassis" in capsys.readouterr().out


def test_python_m_fusion2solidcraft_runs_the_cli(tmp_path):
    import os
    import subprocess
    import sys

    converter = Path(__file__).resolve().parents[2] / "converter"
    env = dict(os.environ, PYTHONPATH=str(converter))
    missing = tmp_path / "missing.fusion-bundle"
    done = subprocess.run([sys.executable, "-m", "fusion2solidcraft", "convert", str(missing), str(tmp_path / "o.sc")],
                          capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert done.returncode == 1
    assert "There is no bundle file at" in done.stderr


def test_importing_main_does_not_run_the_cli(monkeypatch):
    import importlib
    import sys

    monkeypatch.setattr(cli, "main", lambda: pytest.fail("the CLI ran on import"))
    sys.modules.pop("fusion2solidcraft.__main__", None)
    importlib.import_module("fusion2solidcraft.__main__")


def test_cli_prints_the_report_warnings_to_stderr(make_bundle, tmp_path, monkeypatch, capsys):
    from fusion2solidcraft.convert import GONE_RULE_OFF

    fake_open(monkeypatch, fake())
    assert cli.main(["convert", plate(make_bundle), str(tmp_path / "out.sc")]) == 0
    captured = capsys.readouterr()
    assert f"Warning: {GONE_RULE_OFF}" in captured.err.splitlines()
    assert "Warning" not in captured.out
