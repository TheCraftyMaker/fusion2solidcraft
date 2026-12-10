"""The final compare passes on shape parity: what only one of two paired bodies has is below the tolerance."""

import pytest

from fusion2solidcraft import convert as convert_module
from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.check import sc_body
from fusion2solidcraft.mcp_client import McpError, McpServerExited, McpTimeout
from fusion2solidcraft.parity import final_check
from scfakes import FakeSession, box_mm, holed_box_step, holed_box_steps, open_session
from test_convert import TALLER, fake, plate_bundle, run

STEP = b"STEP-ALL"


def run_with(make_bundle, step_body, session=None):
    session = session or fake()
    session.step_bodies[STEP] = [step_body]
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    return report.final_check, session


def test_equal_shapes_pass_and_the_design_is_left_alone(make_bundle):
    check, session = run_with(make_bundle, box_mm(*TALLER))
    assert check["ok"] is True and check["reasons"] == []
    assert "notes" not in check
    assert check["pairs"] == [{"body": "Body1", "result": "pass", "only_in_solidcraft_mm3": 0.0,
                               "only_in_fusion_mm3": 0.0, "max_deviation_mm": None, "max_thickness_mm": 0.0,
                               "notes": []}]
    assert list(session.bodies) == ["Body1"]
    assert session.bodies["Body1"] == box_mm(*TALLER)


def test_a_moved_hole_fails_although_volume_area_and_bbox_agree(make_bundle):
    session = fake()
    session.leftovers[(None, "moved")] = [box_mm(0, 0, 0, 3, 3, 10)]
    session.leftovers[("moved", None)] = [box_mm(0, 0, 0, 3, 3, 10)]
    check, session = run_with(make_bundle, dict(box_mm(*TALLER), shape="moved"), session)
    assert check["ok"] is False
    assert check["reasons"] == ["Body1: shape differs: 90 mm3 only in SolidCraft, 90 mm3 only in Fusion "
                                "(limit 0.16 mm3)"]
    assert check["pairs"][0]["result"] == "fail"
    assert check["pairs"][0]["only_in_solidcraft_mm3"] == 90.0
    assert list(session.bodies) == ["Body1"]


def test_the_limit_is_the_larger_of_the_relative_and_the_absolute_volume(make_bundle):
    session = fake()
    session.leftovers[(None, "x")] = [box_mm(0, 0, 0, 20, 10, 0.0005)]  # 0.1 mm3 of 1600: under 0.16
    session.leftovers[("x", None)] = [box_mm(0, 0, 0, 20, 10, 0.0005)]
    check, _ = run_with(make_bundle, dict(box_mm(*TALLER), shape="x"), session)
    assert check["ok"] is True, check
    assert check["pairs"][0]["max_thickness_mm"] == 0.0005


def test_a_thick_difference_fails_the_bbox_check_even_under_the_volume_limit(make_bundle):
    session = fake()
    session.leftovers[(None, "x")] = [box_mm(0, 0, 0, 0.1, 0.1, 0.1)]  # 0.001 mm3
    session.leftovers[("x", None)] = []
    check, _ = run_with(make_bundle, dict(box_mm(*TALLER), shape="x"), session)
    assert check["ok"] is False
    assert check["reasons"] == ["Body1: the difference is 0.1 mm thick (limit 0.01 mm)"]


def test_a_difference_in_several_pieces_adds_up(make_bundle):
    session = fake()
    session.leftovers[(None, "x")] = [box_mm(0, 0, 0, 1, 1, 0.1), box_mm(5, 0, 0, 6, 1, 0.1)]
    session.leftovers[("x", None)] = []
    check, _ = run_with(make_bundle, dict(box_mm(*TALLER), shape="x"), session)
    assert check["pairs"][0]["only_in_solidcraft_mm3"] == pytest.approx(0.2)
    assert check["ok"] is False


def test_a_count_difference_is_a_note_and_not_a_failure(make_bundle):
    check, _ = run_with(make_bundle, box_mm(*TALLER, faces=6, edges=14))
    assert check["ok"] is True and check["reasons"] == []
    assert check["notes"] == ["Body1: edges 12, Fusion 14"]
    assert check["pairs"][0]["notes"] == ["Body1: edges 12, Fusion 14"]


@pytest.mark.parametrize("error", [McpError("kernel failure"), McpTimeout("no reply to tools/call within 300 s")])
def test_a_failed_boolean_leaves_the_pair_undecided(make_bundle, error):
    session = fake()
    session.fail["solid.combine"] = lambda params: error
    check, session = run_with(make_bundle, box_mm(*TALLER), session)
    assert check["ok"] is False
    assert check["reasons"] == [f"Body1: SolidCraft could not compute the difference ({error})"]
    assert check["pairs"][0]["result"] == "undecided"
    assert list(session.bodies) == ["Body1"]


def test_a_refused_boolean_step_leaves_the_pair_undecided(make_bundle):
    session = fake()
    session.fail["solid.combine"] = lambda params: True
    check, _ = run_with(make_bundle, box_mm(*TALLER), session)
    assert check["reasons"] == ["Body1: SolidCraft could not compute the difference (step 0: refused by the fake)"]


def test_a_server_that_exits_stops_the_compare(make_bundle):
    session = fake()
    session.fail["solid.combine"] = lambda params: McpServerExited("the MCP server exited")
    session.step_bodies[STEP] = [box_mm(*TALLER)]
    with pytest.raises(convert_module.ConversionError, match="final compare"):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_geometry_decides_the_pair_and_the_next_candidate_is_tried():
    session = FakeSession({"A1": dict(box_mm(0, 0, 0, 10, 10, 10), shape="left"),
                           "A2": dict(box_mm(0, 0, 0, 10, 10, 10), shape="right"),
                           "F1": dict(box_mm(0, 0, 0, 10, 10, 10), shape="right"),
                           "F2": dict(box_mm(0, 0, 0, 10, 10, 10), shape="left")})
    measured = {b["name"]: sc_body(b) for b in session.measure()["bodies"]}
    check = final_check(session, [measured["A1"], measured["A2"]], [measured["F1"], measured["F2"]])
    assert check["ok"] is True, check
    assert [(p["body"]) for p in check["pairs"]] == ["A2", "A1"]
    assert sorted(session.bodies) == ["A1", "A2", "F1", "F2"]


def test_no_geometry_partner_is_still_a_failure(make_bundle):
    check, _ = run_with(make_bundle, box_mm(0, 0, 0, 20, 10, 9))
    assert check["ok"] is False
    assert check["reasons"][0].startswith("step:1: no partner; nearest Body1: volume")
    assert "pairs" not in check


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
    assert check["pairs"][0]["only_in_solidcraft_mm3"] == pytest.approx(0, abs=1e-3)
    assert check["pairs"][0]["only_in_fusion_mm3"] == pytest.approx(0, abs=1e-3)


@pytest.mark.solidcraft
def test_live_a_moved_hole_fails_with_equal_volume_area_and_bbox(make_bundle, solidcraft_cli, tmp_path):
    check = _live_compare(make_bundle, solidcraft_cli, tmp_path, 10, 30)
    assert check["ok"] is False
    assert check["reasons"][0].startswith("Plate: shape differs: 282.743 mm3 only in SolidCraft, 282.743 mm3")
    assert check["pairs"][0]["result"] == "fail"
