import pytest

from fusion2solidcraft.convert import convert
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from scfakes import FakeSession
from scshapes import Box, box_mm
from sclive import live_step
from derive_support import derive_bundle


def chassis_components(**visibility):
    return [{"id": "c1", "name": "Body", "bodies": [dict({"token": "tk", "name": "Chassis"}, **visibility)]}]


def hidden_chassis_run(tmp_path, components, session=None):
    """The police station case: Fusion hides Chassis, so export.step holds no body."""
    session = session or FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    session.step_bodies.setdefault(b"STEP-NONE", [])
    bundle = derive_bundle(tmp_path, export=b"STEP-NONE", components=components)
    report = Report()
    convert(bundle, session, report, lambda *a: None)
    return report, session


def test_final_compare_leaves_out_a_body_that_is_hidden_in_fusion(tmp_path):
    report, session = hidden_chassis_run(tmp_path, chassis_components(visible=False, is_visible=False))
    assert report.final_check == {"ok": True, "reasons": [],
                                  "notes": ["hidden in Fusion, not in export.step: Chassis"]}
    assert session.hidden == ["Chassis"]
    assert session.log[-2:] == [("restore", "final-compare"), ("hide_bodies", ["Chassis"])]
    assert report.to_json()["final_check"]["notes"] == ["hidden in Fusion, not in export.step: Chassis"]


def test_hidden_body_is_still_in_the_design_when_the_compare_has_a_real_difference(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-NONE"] = [box_mm(Box(0, 0, 0, 1, 1, 1))]
    report, _ = hidden_chassis_run(tmp_path, chassis_components(visible=False, is_visible=False), session)
    assert report.final_check["ok"] is False
    assert "body count 0 in SolidCraft, 1 in export.step" in report.final_check["reasons"][0]
    assert report.final_check["notes"] == ["hidden in Fusion, not in export.step: Chassis"]


def test_visible_body_is_compared_and_nothing_is_hidden(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-NONE"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    report, session = hidden_chassis_run(tmp_path, chassis_components(visible=True, is_visible=True), session)
    assert report.final_check["ok"] is True, report.final_check
    assert session.calls("hide_bodies") == []


def test_bundle_without_visibility_keys_behaves_as_before(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-NONE"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    report, session = hidden_chassis_run(tmp_path, chassis_components(), session)
    assert report.final_check["ok"] is True, report.final_check
    assert session.calls("hide_bodies") == []


def test_a_body_that_is_off_only_by_its_light_bulb_is_not_in_the_export(tmp_path):
    """`visible` False with `is_visible` missing counts as hidden too, because the light bulb is off."""
    report, _ = hidden_chassis_run(tmp_path, chassis_components(visible=False))
    assert report.final_check["notes"] == ["hidden in Fusion, not in export.step: Chassis"]


def test_a_failed_hide_is_a_note_and_the_compare_still_counts(tmp_path):
    from fusion2solidcraft.mcp_client import McpError

    session = FakeSession()
    session.hide_error = McpError("no such command")
    report, _ = hidden_chassis_run(tmp_path, chassis_components(is_visible=False), session)
    assert report.final_check["ok"] is True
    assert report.final_check["notes"] == [
        "hidden in Fusion, not in export.step: Chassis",
        "SolidCraft could not hide these bodies: Chassis (no such command)"]


@pytest.mark.solidcraft
def test_live_hidden_body_is_left_out_of_the_compare_and_hidden_in_the_design(solidcraft_cli, tmp_path):
    """The export holds only the plate. Chassis is hidden in Fusion, so the compare leaves it out and SolidCraft hides it."""
    from fusion2solidcraft.convert import _final_compare
    from fusion2solidcraft.parity import hide_in_design as _hide_in_design

    export = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 20, "width": 10, "height": 5, "body_name": "Plate"}},
            {"command": "solid.box", "params": {"length": 3, "width": 3, "height": 3, "corner": [50, 0, 0],
                                               "body_name": "Chassis"}},
        ])
        bundle = derive_bundle(tmp_path, export=export)
        check = _final_compare(bundle, session, ["Chassis"])
        assert check["ok"] is True, check
        _hide_in_design(session, ["Chassis"], check)
        assert check["notes"] == ["hidden in Fusion, not in export.step: Chassis"]
        assert [b["name"] for b in session.measure()["bodies"]] == ["Plate", "Chassis"]
        assert session.hide_bodies(["Chassis"]) == ["Chassis"]
        assert _final_compare(bundle, session)["ok"] is False
    finally:
        session.close()
