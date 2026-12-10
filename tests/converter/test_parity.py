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
    assert check["pairs"][0]["max_thickness_mm"] == pytest.approx(0.0005, rel=1e-3)


def test_a_thick_difference_fails_the_bbox_check_even_under_the_volume_limit(make_bundle):
    session = fake()
    session.leftovers[(None, "x")] = [box_mm(0, 0, 0, 0.1, 0.1, 0.1)]  # 0.001 mm3
    session.leftovers[("x", None)] = []
    check, _ = run_with(make_bundle, dict(box_mm(*TALLER), shape="x"), session)
    assert check["ok"] is False
    assert check["reasons"] == ["Body1: the difference is 0.0333 mm thick (limit 0.01 mm)"]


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


def test_a_failed_boolean_leaves_the_pair_undecided(make_bundle):
    error = McpError("kernel failure")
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


# --- fix round 1 -----------------------------------------------------------------------------------------------------

def _piece(volume, area, lo, hi):
    return {"volume_mm3": volume, "area_mm2": area, "faces": 6, "edges": 12, "bbox": {"min": lo, "max": hi}}


def _leftover_check(make_bundle, piece):
    session = fake()
    session.leftovers[(None, "x")] = [piece]
    session.leftovers[("x", None)] = []
    return run_with(make_bundle, dict(box_mm(*TALLER), shape="x"), session)[0]


def test_a_reply_that_says_nothing_about_the_bodies_is_undecided(make_bundle):
    for reply in ({}, {"feature": 7}, None):
        session = fake()
        session.effects["solid.combine"] = lambda s, params, reply=reply: reply
        check, session = run_with(make_bundle, box_mm(*TALLER), session)
        assert check["ok"] is False and check["pairs"][0]["result"] == "undecided", reply
        assert "could not compute the difference" in check["reasons"][0]
        assert list(session.bodies) == ["Body1"]


def test_nothing_left_needs_the_target_in_removed_bodies_or_gone_from_the_design(make_bundle):
    session = fake()
    # The reply lists no changed body and does not name the target as removed, and the target is still there.
    session.effects["solid.combine"] = lambda s, params: {"changed_bodies": [], "created_bodies": [],
                                                          "removed_bodies": []}
    check, _ = run_with(make_bundle, box_mm(*TALLER), session)
    assert check["pairs"][0]["result"] == "undecided"


def test_a_diagonal_sliver_passes_when_its_own_thickness_is_small(make_bundle):
    check = _leftover_check(make_bundle, _piece(0.1, 40.0, [0, 0, 0], [10, 10, 10]))
    assert check["ok"] is True, check
    assert check["pairs"][0]["max_thickness_mm"] == pytest.approx(0.005)


def test_a_needle_under_the_volume_limit_passes(make_bundle):
    check = _leftover_check(make_bundle, _piece(0.0025, 2.0, [0, 0, 0], [100, 0.005, 0.005]))
    assert check["ok"] is True, check


def test_a_piece_without_a_valid_bbox_is_undecided(make_bundle):
    for piece in (dict(box_mm(0, 0, 0, 1, 1, 1), bbox=None), {k: v for k, v in box_mm(0, 0, 0, 1, 1, 1).items()
                                                               if k != "bbox"}):
        check = _leftover_check(make_bundle, piece)
        assert check["pairs"][0]["result"] == "undecided"


def test_a_timeout_stops_the_final_compare(make_bundle):
    session = fake()
    session.fail["solid.combine"] = lambda params: McpTimeout("no reply to tools/call within 300 s")
    session.step_bodies[STEP] = [box_mm(*TALLER)]
    with pytest.raises(convert_module.ConversionError, match="half-cut body"):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_a_failed_restore_stops_the_final_compare_even_after_a_refused_boolean(make_bundle):
    session = fake()
    session.fail["solid.combine"] = lambda params: McpError("kernel failure")
    original = session.restore

    def restore(name):
        if name == "parity":
            raise McpError("restore refused")
        original(name)

    session.restore = restore
    session.step_bodies[STEP] = [box_mm(*TALLER)]
    with pytest.raises(convert_module.ConversionError, match="half-cut body"):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_a_failed_checkpoint_is_undecided_and_is_not_restored(make_bundle):
    session = fake()
    original = session.checkpoint

    def checkpoint(name):
        if name == "parity":
            raise McpError("no checkpoint")
        original(name)

    session.checkpoint = checkpoint
    check, session = run_with(make_bundle, box_mm(*TALLER), session)
    assert check["pairs"][0]["result"] == "undecided"
    assert ("restore", "parity") not in session.log


def test_imported_bodies_that_take_a_name_in_use_fail_the_compare(make_bundle):
    session = fake()
    session.import_names = ["Body1"]
    check, _ = run_with(make_bundle, box_mm(*TALLER), session)
    assert check["ok"] is False
    assert "already in use" in check["reasons"][0]


def test_a_shared_body_is_cut_as_an_independent_copy_and_that_copy_is_the_one_removed(make_bundle):
    session = fake()

    def cut(s, params):
        copy_name = params["target"] + " (2)"
        return {"changed_bodies": [], "created_bodies": [], "removed_bodies": [copy_name],
                "independent": [{"body": params["target"], "copy": copy_name}]}

    session.effects["solid.combine"] = cut
    check, _ = run_with(make_bundle, box_mm(*TALLER), session)
    assert check["ok"] is True, check


@pytest.mark.parametrize("bbox", [{"min": [0, 0, 0], "max": []}, {"min": [0, 0], "max": [1, 1]}, [0, 0, 0, 1], []])
def test_a_bbox_that_is_not_three_corner_coordinates_is_refused_before_it_is_used(bbox):
    from fusion2solidcraft.parity import _thickness

    with pytest.raises(ValueError, match="3 corner coordinates"):
        _thickness({"bbox": bbox, "volume_mm3": 1.0})
