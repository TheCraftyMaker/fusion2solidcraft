import sys
import tempfile
from pathlib import Path

import pytest

from fusion2solidcraft import session as sc
from fusion2solidcraft.mcp_client import McpClient
from fusion2solidcraft.session import SolidCraftSession, StepFailed, open_session

FAKE = str(Path(__file__).resolve().parent.parent / "fakes" / "mcp_server.py")


@pytest.fixture
def fake_session():
    client = McpClient([sys.executable, FAKE])
    client.start()
    session = SolidCraftSession(client, tempfile.mkdtemp(prefix="f2s-test-"))
    yield session
    session.close()


def fake_log(session):
    return session._client.call("log", {})["calls"]


def test_batch_returns_results(fake_session):
    steps = [{"command": "a", "params": {}}, {"command": "b", "params": {}}]
    assert fake_session.batch(steps) == steps


def test_batch_failure_names_step(fake_session):
    steps = [{"command": "a", "params": {}}, {"command": "b", "params": {}}, {"command": "fail", "params": {}}]
    with pytest.raises(StepFailed) as caught:
        fake_session.batch(steps)
    assert caught.value.step == 2
    assert "boom" in caught.value.message


def test_checkpoint_and_restore_use_the_server_ids(fake_session):
    fake_session.checkpoint("a")
    fake_session.checkpoint("b")
    fake_session.restore("a")
    calls = [c for c in fake_log(fake_session) if c[0].startswith("edit.")]
    assert calls[-1] == [sc.CMD_RESTORE, {"checkpoint": 1}]
    with pytest.raises(KeyError):
        fake_session.restore("b")


def test_import_step_renames_created_bodies(fake_session):
    assert fake_session.import_step(b"ISO-10303-21;", ["Wall", "Roof"]) == ["Wall", "Roof"]
    calls = fake_log(fake_session)
    insert = next(c for c in calls if c[0] == sc.CMD_IMPORT_STEP)
    assert insert[1]["path"].endswith(".step")
    assert fake_session.body_names() == ["B", "C", "Wall", "Roof"]


def test_import_step_name_count_mismatch_leaves_design_unchanged(fake_session):
    with pytest.raises(ValueError):
        fake_session.import_step(b"x", ["only-one"])
    assert fake_session.body_names() == ["B", "C"]


def test_import_step_swap_uses_temporary_names(fake_session):
    assert fake_session.import_step(b"x", ["X2", "X1"]) == ["X2", "X1"]
    assert fake_session.body_names() == ["B", "C", "X2", "X1"]
    renames = [s["params"] for c in fake_log(fake_session) if c[0] == "batch" for s in c[1]["commands"]]
    assert all(r["name"].startswith("__f2s_tmp_") or r["body"].startswith("__f2s_tmp_") for r in renames)


def test_import_step_name_in_use_restores_design(fake_session):
    with pytest.raises(ValueError):
        fake_session.import_step(b"x", ["B", "C"])
    assert fake_session.body_names() == ["B", "C"]


def test_import_step_avoids_name_of_removed_body(fake_session):
    """SolidCraft refuses a rename to a name that a removed body holds, and body_names does not list that name."""
    fake_session._client.call("hold", {"names": ["Body1", "Body1 (2)"]})
    assert fake_session.import_step(b"x", ["Body1", "Body"]) == ["Body1 (3)", "Body"]
    assert fake_session.body_names() == ["B", "C", "Body1 (3)", "Body"]


def test_import_step_takes_the_second_name_when_only_the_wanted_one_is_held(fake_session):
    fake_session._client.call("hold", {"names": ["Body1"]})
    assert fake_session.import_step(b"x", ["Body1", "Body"]) == ["Body1 (2)", "Body"]
    assert fake_session.body_names() == ["B", "C", "Body1 (2)", "Body"]


def name_attempts(session, wanted):
    """The names that the session tried to give a body after the temporary one: `wanted` and its numbered names."""
    steps = [s["params"] for c in fake_log(session) if c[0] == "batch" for s in c[1]["commands"]]
    return [p["name"] for p in steps if p["name"] == wanted or p["name"].startswith(wanted + " (")]


def test_import_step_with_every_candidate_name_held_raises_import_refused(fake_session):
    fake_session._client.call("hold", {"names": ["Body1"] + [f"Body1 ({n})" for n in range(2, sc.MAX_NAME_TRIES + 1)]})
    with pytest.raises(sc.ImportRefused):
        fake_session.import_step(b"x", ["Body1", "Body"])
    assert fake_session.body_names() == ["B", "C"]
    assert len(name_attempts(fake_session, "Body1")) == sc.MAX_NAME_TRIES


def test_import_step_takes_the_last_candidate_name(fake_session):
    fake_session._client.call("hold", {"names": ["Body1"] + [f"Body1 ({n})" for n in range(2, sc.MAX_NAME_TRIES)]})
    last = f"Body1 ({sc.MAX_NAME_TRIES})"
    assert fake_session.import_step(b"x", ["Body1", "Body"]) == [last, "Body"]


class StubClient:
    """A client without a server: checkpoints count up, file.insert_step raises `insert_error`, and every restore
    raises McpError."""

    def __init__(self, insert_error):
        self.insert_error = insert_error
        self.calls = []
        self.checkpoints = 0

    def call(self, tool, args, timeout=None):
        self.calls.append((tool, args))
        if tool == "inspect_design":
            return {"bodies": []}
        if args.get("id") == sc.CMD_CHECKPOINT:
            self.checkpoints += 1
            return {"checkpoint": self.checkpoints}
        if args.get("id") == sc.CMD_IMPORT_STEP:
            raise self.insert_error
        if args.get("id") == sc.CMD_RESTORE:
            raise sc.McpError("the restore failed")
        return {}


@pytest.mark.parametrize("error_type", [sc.McpServerExited, sc.McpTimeout])
def test_a_dead_or_hung_server_during_the_import_skips_the_restore(tmp_path, error_type):
    client = StubClient(error_type("gone"))
    session = SolidCraftSession(client, str(tmp_path))
    with pytest.raises(sc.McpError) as caught:
        session.import_step(b"x", ["Wall"])
    assert type(caught.value) is error_type
    assert [a["id"] for t, a in client.calls if t == "call_command" and a["id"] == sc.CMD_RESTORE] == []


def test_cli_version_with_a_non_zero_exit_raises(monkeypatch):
    def run(argv, **kwargs):
        return sc.subprocess.CompletedProcess(argv, 3, stdout="solidcraft-cli 0.60.1\n", stderr="licence missing\n")

    monkeypatch.setattr(sc.subprocess, "run", run)
    with pytest.raises(sc.McpError, match="licence missing"):
        sc._cli_version("solidcraft-cli")


def test_refused_insert_step_raises_import_refused_and_restores_design(fake_session):
    fake_session._client.call("flags", {"refuse_insert": True})
    with pytest.raises(sc.ImportRefused):
        fake_session.import_step(b"x", ["Wall", "Roof"])
    assert fake_session.body_names() == ["B", "C"]


def test_server_exit_during_the_rename_stays_fatal(fake_session):
    from fusion2solidcraft.mcp_client import McpServerExited

    fake_session._client.call("flags", {"exit_on_rename": True})
    with pytest.raises(McpServerExited):
        fake_session.import_step(b"x", ["Wall", "Roof"])


def test_remove_bodies_and_body_names(fake_session):
    fake_session.remove_bodies(["B"])
    assert fake_session.body_names() == ["B", "C"]


def test_save_overwrites_the_given_path(fake_session, tmp_path):
    fake_session.save(str(tmp_path / "out.sc"))
    save = next(c for c in fake_log(fake_session) if c[0] == sc.CMD_SAVE)
    assert save[1]["path"].endswith("out.sc") and save[1]["overwrite"] is True


@pytest.mark.solidcraft
def test_live_box_roundtrip(solidcraft_cli, tmp_path):
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([{"command": "solid.box", "params": {"length": 10, "width": 20, "height": 30, "body_name": "B"}}])
        box_volume = session.measure()["bodies"][0]["volume_mm3"]
        assert box_volume == pytest.approx(6000.0)
        session.checkpoint("box")
        session.batch([{"command": "solid.box", "params": {
            "length": 5, "width": 5, "height": 40, "corner": [2, 2, -5], "operation": "cut", "targets": ["B"]}}])
        assert session.measure()["bodies"][0]["volume_mm3"] < box_volume
        session.restore("box")
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(box_volume)
        assert session.topology("B")["body"] == "B"
        target = tmp_path / "box.sc"
        session.save(str(target))
        assert target.stat().st_size > 0
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_import_step(solidcraft_cli, tmp_path):
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 10, "width": 20, "height": 30, "body_name": "A1"}},
            {"command": "solid.box", "params": {"length": 5, "width": 5, "height": 5, "corner": [50, 0, 0], "body_name": "A2"}},
        ])
        step = tmp_path / "a.step"
        session._command("file.export_step", {"path": str(step)})
        session.close()

        session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
        data = step.read_bytes()
        with pytest.raises(ValueError):
            session.import_step(data, ["only-one"])
        assert session.body_names() == []
        assert session.import_step(data, ["Wall", "Roof"]) == ["Wall", "Roof"]
        assert sorted(session.body_names()) == ["Roof", "Wall"]
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes["Wall"] == pytest.approx(6000.0) and volumes["Roof"] == pytest.approx(125.0)
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_import_step_of_a_name_that_a_removed_body_held_completes(solidcraft_cli, tmp_path):
    """Checks only that the import completes. 0.60.1 accepts this name in a small design, so the refusal and the
    `X (2)` result are proven only by the police run (rerun-3b, timeline item 153, `Body1 (2)`)."""
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([{"command": "solid.box", "params": {"length": 5, "width": 5, "height": 5, "body_name": "W"}}])
        step = tmp_path / "w.step"
        session._command("file.export_step", {"path": str(step)})
        session.close()

        session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
        session.batch([
            {"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "body_name": "A"}},
            {"command": "solid.box", "params": {"length": 4, "width": 4, "height": 4, "corner": [3, 3, 3],
                                                "body_name": "X"}},
            {"command": "solid.remove", "params": {"bodies": ["X"], "name": "RemoveX"}},
        ])
        assert "X" not in session.body_names()
        (name,) = session.import_step(step.read_bytes(), ["X"])
        assert name in ("X", "X (2)")
        assert sorted(session.body_names()) == ["A", name]
    finally:
        session.close()
