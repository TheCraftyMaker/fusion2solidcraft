"""The final compare passes on shape parity: two paired bodies agree when inspect.compare finds their surfaces within
the tolerance."""

import pytest

from fusion2solidcraft import convert as convert_module
from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.check import sc_body
from fusion2solidcraft.mcp_client import McpError, McpServerExited, McpTimeout
from fusion2solidcraft.parity import FAIL, PASS, UNDECIDED, final_check, judge
from fusion2solidcraft.shape import TOLERANCE_MM
from scfakes import FakeSession
from scshapes import Box, box_mm
from sclive import holed_box_step, holed_box_steps
from fusion2solidcraft.launch import open_session
from convert_support import TALLER, fake, plate_bundle, run

STEP = b"STEP-ALL"


def run_with(make_bundle, step_body, session=None):
    session = session or fake()
    session.step_bodies[STEP] = [step_body]
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    return report.final_check, session


def pair_of(session, a="A", b="B"):
    measured = {x["name"]: sc_body(x) for x in session.measure()["bodies"]}
    return measured[a], measured[b]


def test_equal_shapes_pass_and_the_design_is_left_alone(make_bundle):
    check, session = run_with(make_bundle, box_mm(TALLER))
    assert check["ok"] is True and check["reasons"] == []
    assert "notes" not in check
    assert check["pairs"] == [{"body": "Body1", "result": "pass", "max_deviation_mm": 0.0, "notes": []}]
    assert list(session.bodies) == ["Body1"]
    assert session.bodies["Body1"] == box_mm(TALLER)
    assert session.calls("compare")[-1][3] == TOLERANCE_MM


def test_a_moved_hole_fails_although_volume_area_and_bbox_agree(make_bundle):
    session = fake()
    session.deviations[(None, "moved")] = 6.5
    check, session = run_with(make_bundle, dict(box_mm(TALLER), shape="moved"), session)
    assert check["ok"] is False
    assert check["reasons"] == ["Body1: shape differs: the surfaces deviate by up to 6.5 mm (limit 0.01 mm)"]
    assert check["pairs"][0]["result"] == "fail"
    assert check["pairs"][0]["max_deviation_mm"] == 6.5
    assert list(session.bodies) == ["Body1"]


def test_judge_passes_within_tolerance():
    session = FakeSession({"A": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="x"),
                           "B": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="y")})
    for gap in (0.0, 0.004, TOLERANCE_MM):
        session.deviations[("x", "y")] = gap
        pair = judge(session, *pair_of(session))
        assert pair["result"] == PASS and pair["max_deviation_mm"] == gap and "reasons" not in pair


def test_judge_fails_over_tolerance():
    session = FakeSession({"A": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="x"),
                           "B": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="y")})
    session.deviations[("x", "y")] = 0.0101
    pair = judge(session, *pair_of(session))
    assert pair["result"] == FAIL and pair["max_deviation_mm"] == 0.0101
    assert pair["reasons"] == ["A: shape differs: the surfaces deviate by up to 0.0101 mm (limit 0.01 mm)"]


def test_a_count_difference_is_a_note_and_not_a_failure(make_bundle):
    check, _ = run_with(make_bundle, box_mm(TALLER, faces=6, edges=14))
    assert check["ok"] is True and check["reasons"] == []
    assert check["notes"] == ["Body1: edges 12, Fusion 14"]
    assert check["pairs"][0]["notes"] == ["Body1: edges 12, Fusion 14"]


def test_a_failed_compare_leaves_the_pair_undecided(make_bundle):
    error = McpError("kernel failure")
    session = fake()
    session.fail["inspect.compare"] = lambda params: error
    check, session = run_with(make_bundle, box_mm(TALLER), session)
    assert check["ok"] is False
    assert check["reasons"] == [f"Body1: SolidCraft could not compute the difference ({error})"]
    assert check["pairs"][0]["result"] == UNDECIDED
    assert list(session.bodies) == ["Body1"]


def test_a_reply_without_a_number_leaves_the_pair_undecided(make_bundle):
    for reply in ({}, {"identical": True}, None):
        session = fake()
        session.effects["inspect.compare"] = lambda s, params, reply=reply: reply
        check, session = run_with(make_bundle, box_mm(TALLER), session)
        assert check["ok"] is False and check["pairs"][0]["result"] == UNDECIDED, reply
        assert "could not compute the difference" in check["reasons"][0]
        assert list(session.bodies) == ["Body1"]


@pytest.mark.parametrize("error", [McpServerExited("the MCP server exited"),
                                   McpTimeout("no reply to tools/call within 300 s")])
def test_a_server_that_exits_or_hangs_stops_the_compare(make_bundle, error):
    session = fake()
    session.fail["inspect.compare"] = lambda params: error if session.calls("insert_step")[-1][1] == STEP else None
    session.step_bodies[STEP] = [box_mm(TALLER)]
    with pytest.raises(convert_module.ConversionError, match="final compare"):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_a_failed_restore_stops_the_final_compare_even_after_an_undecided_pair(make_bundle):
    session = fake()
    session.fail["inspect.compare"] = lambda params: McpError("kernel failure")
    original = session.restore

    def restore(name):
        if name == "final-compare":
            raise McpError("restore refused")
        original(name)

    session.restore = restore
    session.step_bodies[STEP] = [box_mm(TALLER)]
    with pytest.raises(convert_module.ConversionError, match="may hold the bodies of export.step"):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_geometry_decides_the_pair_and_the_next_candidate_is_tried():
    session = FakeSession({"A1": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="left"),
                           "A2": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="right"),
                           "F1": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="right"),
                           "F2": dict(box_mm(Box(0, 0, 0, 10, 10, 10)), shape="left")})
    measured = {b["name"]: sc_body(b) for b in session.measure()["bodies"]}
    check = final_check(session, [measured["A1"], measured["A2"]], [measured["F1"], measured["F2"]])
    assert check["ok"] is True, check
    assert [(p["body"]) for p in check["pairs"]] == ["A2", "A1"]
    assert sorted(session.bodies) == ["A1", "A2", "F1", "F2"]


def test_no_geometry_partner_is_still_a_failure(make_bundle):
    check, _ = run_with(make_bundle, box_mm(Box(0, 0, 0, 20, 10, 9)))
    assert check["ok"] is False
    assert check["reasons"][0].startswith("step:1: no partner; nearest Body1: volume")
    assert "pairs" not in check


def test_imported_bodies_that_take_a_name_in_use_fail_the_compare(make_bundle):
    session = fake()
    session.import_names = ["Body1"]
    check, _ = run_with(make_bundle, box_mm(TALLER), session)
    assert check["ok"] is False
    assert "already in use" in check["reasons"][0]


# --- live ------------------------------------------------------------------------------------------------------------

def _live_compare(make_bundle, cli, tmp_path, our_hole_x, their_hole_x):
    export = holed_box_step(cli, tmp_path, their_hole_x)
    bundle = load_bundle(make_bundle([], export=export))
    session = open_session(cli=cli, allow_paths=[str(tmp_path)])
    try:
        session.batch(holed_box_steps(our_hole_x))
        before = session.measure()["bodies"]
        check = convert_module._final_compare(bundle, session)
        assert session.measure()["bodies"] == before
        assert session.body_names() == ["Plate"]
        return check
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_equal_shapes_pass(make_bundle, solidcraft_cli, tmp_path):
    check = _live_compare(make_bundle, solidcraft_cli, tmp_path, 10, 10)
    assert check["ok"] is True, check
    assert check["pairs"][0]["max_deviation_mm"] <= TOLERANCE_MM


@pytest.mark.solidcraft
def test_live_a_moved_hole_fails_with_equal_volume_area_and_bbox(make_bundle, solidcraft_cli, tmp_path):
    check = _live_compare(make_bundle, solidcraft_cli, tmp_path, 10, 30)
    assert check["ok"] is False
    assert check["reasons"][0].startswith("Plate: shape differs: the surfaces deviate by up to")
    assert check["pairs"][0]["result"] == "fail"
    assert check["pairs"][0]["max_deviation_mm"] > 10 * TOLERANCE_MM
