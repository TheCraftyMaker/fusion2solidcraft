import sys
import tempfile
from pathlib import Path

import pytest

from fusion2solidcraft import session as sc
from fusion2solidcraft.mcp_client import McpClient, McpError, McpServerExited, McpTimeout
from fusion2solidcraft.session import SolidCraftSession, StepFailed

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
            raise McpError("the restore failed")
        return {}


@pytest.mark.parametrize("error_type", [McpServerExited, McpTimeout])
def test_a_dead_or_hung_server_during_the_import_skips_the_restore(tmp_path, error_type):
    client = StubClient(error_type("gone"))
    session = SolidCraftSession(client, str(tmp_path))
    with pytest.raises(McpError) as caught:
        session.import_step(b"x", ["Wall"])
    assert type(caught.value) is error_type
    assert [a["id"] for t, a in client.calls if t == "call_command" and a["id"] == sc.CMD_RESTORE] == []


def test_refused_insert_step_raises_import_refused_and_restores_design(fake_session):
    fake_session._client.call("flags", {"refuse_insert": True})
    with pytest.raises(sc.ImportRefused):
        fake_session.import_step(b"x", ["Wall", "Roof"])
    assert fake_session.body_names() == ["B", "C"]


def test_server_exit_during_the_rename_stays_fatal(fake_session):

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


def import_calls(session):
    """The commands that moved an import, in order: the insert, the move of its feature and the removal of its component."""
    wanted = (sc.CMD_IMPORT_STEP, sc.CMD_MOVE_FEATURES, sc.CMD_DELETE_COMPONENT)
    return [c for c in fake_log(session) if c[0] in wanted]


def test_import_step_makes_an_independent_copy(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"])
    insert = import_calls(fake_session)[0]
    assert insert[1]["link"] is False and insert[1]["flatten"] is True


def test_import_step_moves_the_import_into_the_component_and_removes_the_import_component(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"], "Supports")
    assert [c[0] for c in import_calls(fake_session)] == [sc.CMD_IMPORT_STEP, sc.CMD_MOVE_FEATURES, sc.CMD_DELETE_COMPONENT]
    assert import_calls(fake_session)[1][1] == {"features": [9], "component": "Supports"}
    assert import_calls(fake_session)[2][1] == {"component": 7}


def test_import_step_into_the_root_moves_to_the_root(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"])
    assert import_calls(fake_session)[1][1] == {"features": [9], "component": 0}


def test_import_step_leaves_the_import_component_when_the_move_is_refused(fake_session):
    """A component that is placed more than once refuses component.move_features. The import then stays in its own
    component, which is better than losing Fusion's bodies."""
    fake_session._client.call("flags", {"refuse_move": True})
    assert fake_session.import_step(b"x", ["Wall", "Roof"], "Supports") == ["Wall", "Roof"]
    assert [c[0] for c in import_calls(fake_session)] == [sc.CMD_IMPORT_STEP, sc.CMD_MOVE_FEATURES]


def test_insert_step_makes_an_independent_copy_and_keeps_the_import_component(fake_session):
    assert fake_session.insert_step(b"x") == ["X1", "X2"]
    assert [c[0] for c in import_calls(fake_session)] == [sc.CMD_IMPORT_STEP]
    assert import_calls(fake_session)[0][1]["link"] is False


def rename_calls(session):
    return [c[1] for c in fake_log(session) if c[0] == sc.CMD_RENAME_FEATURE]


def test_import_step_names_the_import_feature_after_the_fusion_item(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"], "Supports", feature_name="Extrude5")
    assert rename_calls(fake_session) == [{"feature": 9, "name": "Extrude5"}]
    # The rename comes after the move and the delete.
    kinds = [c[0] for c in fake_log(fake_session) if c[0] in (sc.CMD_MOVE_FEATURES, sc.CMD_DELETE_COMPONENT, sc.CMD_RENAME_FEATURE)]
    assert kinds == [sc.CMD_MOVE_FEATURES, sc.CMD_DELETE_COMPONENT, sc.CMD_RENAME_FEATURE]


def test_import_step_without_a_feature_name_keeps_the_name_that_solidcraft_gave(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"])
    assert rename_calls(fake_session) == []


@pytest.mark.parametrize("taken, expected", [
    (["Extrude5"], "Extrude5 (2)"),
    (["Extrude5", "Extrude5 (2)"], "Extrude5 (3)"),
    (["Other"], "Extrude5"),
])
def test_import_step_gives_way_when_a_feature_has_the_name(fake_session, taken, expected):
    fake_session._client.call("flags", {"feature_names": taken})
    fake_session.import_step(b"x", ["Wall", "Roof"], feature_name="Extrude5")
    assert rename_calls(fake_session)[0]["name"] == expected


def test_import_step_gives_way_when_a_component_has_the_name(fake_session):
    fake_session._client.call("flags", {"components": ["Window"]})
    fake_session.import_step(b"x", ["Wall", "Roof"], feature_name="Window")
    assert rename_calls(fake_session)[0]["name"] == "Window (2)"


def test_import_step_names_the_feature_even_when_the_move_is_refused(fake_session):
    fake_session._client.call("flags", {"refuse_move": True})
    fake_session.import_step(b"x", ["Wall", "Roof"], "Supports", feature_name="Extrude5")
    assert rename_calls(fake_session) == [{"feature": 9, "name": "Extrude5"}]


def test_import_step_does_not_count_its_own_feature_as_a_clash(fake_session):
    """The fake lists the features by position: the import feature has id 9 here, and holds the wanted name."""
    fake_session._client.call("flags", {"feature_names": ["a"] * 8 + ["Extrude5"]})
    fake_session.import_step(b"x", ["Wall", "Roof"], feature_name="Extrude5")
    assert rename_calls(fake_session)[0]["name"] == "Extrude5"


def test_import_step_keeps_the_import_when_the_rename_is_refused(fake_session):
    fake_session._client.call("flags", {"refuse_rename": True})
    assert fake_session.import_step(b"x", ["Wall", "Roof"], feature_name="Extrude5") == ["Wall", "Roof"]
    assert fake_session.body_names() == ["B", "C", "Wall", "Roof"]


def test_import_step_with_an_empty_feature_name_does_not_rename(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"], feature_name="")
    assert rename_calls(fake_session) == []


def test_import_step_passes_body_index_to_the_insert(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"], body_index=2)
    insert = next(c for c in fake_log(fake_session) if c[0] == sc.CMD_IMPORT_STEP)
    assert insert[1]["body_index"] == 2


def test_import_step_without_body_index_sends_none(fake_session):
    fake_session.import_step(b"x", ["Wall", "Roof"])
    insert = next(c for c in fake_log(fake_session) if c[0] == sc.CMD_IMPORT_STEP)
    assert "body_index" not in insert[1]


def test_import_step_pick_removes_a_body_and_names_the_others(fake_session):
    seen = []

    def pick(created, warnings):
        seen.append((list(created), warnings))
        return [None, "Wall"]

    assert fake_session.import_step(b"x", ["Wall"], pick=pick) == [None, "Wall"]
    removed = [s["params"]["bodies"] for c in fake_log(fake_session) if c[0] == "batch" for s in c[1]["commands"]
               if s["command"] == sc.CMD_REMOVE_BODY]
    assert removed == [["__f2s_tmp_1_0"]]
    assert seen == [(["X1", "X2"], [])]


def test_import_step_pick_gets_the_warnings_of_the_reader(fake_session):
    warnings = ["solid 'B': not imported: shell #353 has no faces"]
    fake_session._client.call("flags", {"insert_replies": [{"warnings": warnings}]})
    seen = []
    fake_session.import_step(b"x", ["Wall", "Roof"], pick=lambda created, given: seen.append(given))
    assert seen == [warnings]


def test_import_step_pick_that_gives_up_leaves_the_design_unchanged(fake_session):
    class GiveUp(Exception):
        pass

    def pick(created, warnings):
        raise GiveUp

    with pytest.raises(GiveUp):
        fake_session.import_step(b"x", ["Wall"], pick=pick)
    assert fake_session.body_names() == ["B", "C"]
