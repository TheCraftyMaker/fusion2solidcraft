"""A STEP of a result that does not give one SolidCraft body for each listed body costs at most that feature."""

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.fallback import apply_fallback
from fusion2solidcraft.mappers.body_ops import map_combine, map_remove
from fusion2solidcraft.mcp_client import McpServerExited
from fusion2solidcraft.parity import hidden_names
from fallback_support import loss, setup
from scshapes import Box, box_cm, box_mm, lumped

WHOLE = Box(0, 0, 0, 30, 10, 5)
LEFT, RIGHT = Box(0, 0, 0, 10, 10, 5), Box(20, 0, 0, 30, 10, 5)
FAR = Box(100, 0, 0, 105, 5, 5)
SKIPPED = "solid 'Body7': not imported: the solid's only face, #27, cannot be made"


def run(make_bundle, result, imported, warnings=()):
    ctx, session, bodies = setup(make_bundle, result=result)
    session.step_bodies = {b"STEP-4": [box_mm(b) for b in imported]}
    session.step_warnings = list(warnings)
    apply_fallback(ctx, "item-4", loss())
    return ctx, session, bodies


def test_the_lumps_of_one_fusion_body_are_all_kept_under_its_name(make_bundle):
    ctx, session, bodies = run(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], [LEFT, RIGHT])
    assert sorted(session.bodies) == ["A", "A (2)", "Other"]
    assert sorted(bodies.sc_names("ta")) == ["A", "A (2)"]
    assert "A (2)" in ctx.losses[-1].message
    assert any("A (2)" in w for w in ctx.warnings)


def test_a_later_fallback_removes_every_lump(make_bundle):
    ctx, session, bodies = run(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], [LEFT, RIGHT])
    session.checkpoint("item-4")
    bodies.checkpoint("item-4")
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.calls("remove_bodies")[-1][1]) == ["A", "A (2)"]


def test_every_lump_of_a_hidden_body_is_hidden(make_bundle):
    _, session, bodies = run(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], [LEFT, RIGHT])

    class Bundle:
        @staticmethod
        def hidden_body_tokens():
            return ["ta"]

    assert hidden_names(Bundle, bodies, session) == ["A", "A (2)"]


def test_a_body_that_matches_nothing_is_removed_and_reported(make_bundle):
    ctx, session, bodies = run(make_bundle, [box_cm("ta", "A", WHOLE)], [FAR, WHOLE])
    assert sorted(session.bodies) == ["A", "Other"]
    assert session.bodies["A"]["volume_mm3"] == 1500
    assert bodies.sc_name("ta") == "A"
    assert "removed 1 imported body that could not be identified" in ctx.losses[-1].message


def test_with_a_solid_that_solidcraft_skips_the_other_bodies_keep_their_names(make_bundle):
    result = [box_cm("tc", "C", FAR), box_cm("ta", "A", WHOLE)]
    ctx, session, bodies = run(make_bundle, result, [WHOLE], [SKIPPED])
    assert sorted(session.bodies) == ["A", "Other"]
    assert bodies.sc_name("ta") == "A" and not bodies.has("tc")
    assert "C (token tc)" in ctx.losses[-1].message
    assert SKIPPED in ctx.losses[-1].message


def test_equal_counts_with_a_skipped_solid_are_not_named_in_order(make_bundle):
    result = [lumped("ta", "A", LEFT, RIGHT), box_cm("tc", "C", FAR)]
    ctx, session, bodies = run(make_bundle, result, [LEFT, RIGHT], [SKIPPED])
    assert sorted(session.bodies) == ["A", "A (2)", "Other"]
    assert not bodies.has("tc")
    assert "C (token tc)" in ctx.losses[-1].message


@pytest.mark.parametrize("imported", [[], [FAR, Box(200, 0, 0, 201, 1, 1)]], ids=["no bodies", "no match"])
def test_when_no_body_is_certain_nothing_is_imported(make_bundle, imported):
    ctx, session, bodies = run(make_bundle, [box_cm("ta", "A", WHOLE)], imported)
    assert sorted(session.bodies) == ["Other"]
    assert not bodies.has("ta")
    message = ctx.losses[-1].message
    assert "the fallback imported nothing" in message and "A (token ta)" in message
    assert "were removed" in message


def test_two_bodies_of_one_shape_with_one_skipped_are_not_named(make_bundle):
    result = [box_cm("ta", "A", WHOLE), box_cm("tc", "C", WHOLE)]
    ctx, session, bodies = run(make_bundle, result, [WHOLE], [SKIPPED])
    assert sorted(session.bodies) == ["Other"]
    assert not bodies.has("ta") and not bodies.has("tc")
    assert "the fallback imported nothing" in ctx.losses[-1].message


def test_one_body_that_the_result_lists_twice_is_imported_once(make_bundle):
    result = [box_cm("ta", "A", WHOLE), box_cm("ta", "A", WHOLE)]
    ctx, session, bodies = run(make_bundle, result, [WHOLE, WHOLE])
    assert sorted(session.bodies) == ["A", "Other"]
    assert bodies.sc_names("ta") == ["A"]
    assert "removed 1 imported body" in ctx.losses[-1].message


def test_a_name_that_an_unmapped_body_holds_gets_a_number(make_bundle):
    ctx, session, bodies = setup(make_bundle, result=[box_cm("tn", "C", WHOLE)])
    session.bodies["C"] = box_mm(FAR)
    session.checkpoint("item-4")
    apply_fallback(ctx, "item-4", loss())
    assert bodies.sc_name("tn") == "C (2)"
    assert "C (2)" in session.bodies


def test_missing_step_data_costs_only_the_feature(make_bundle):
    ctx, session, bodies = setup(make_bundle, step=None)
    apply_fallback(ctx, "item-4", loss())
    assert not bodies.has("ta")
    assert "no results/4.step" in ctx.losses[-1].message
    assert sorted(session.bodies) == ["Other"]


def test_an_import_that_cannot_take_the_names_costs_only_the_feature(make_bundle):
    ctx, session, _ = setup(make_bundle)
    session.import_error = ValueError("the imported bodies could not take the names ['A']")
    apply_fallback(ctx, "item-4", loss())
    assert "the fallback imported nothing" in ctx.losses[-1].message
    assert "could not take the names" in ctx.losses[-1].message


def test_a_stopped_server_still_stops_the_fallback(make_bundle):
    ctx, session, _ = setup(make_bundle)
    session.import_error = McpServerExited("gone")
    with pytest.raises(McpServerExited):
        apply_fallback(ctx, "item-4", loss())


@pytest.mark.parametrize("small", [2, 8], ids=["inside the strict limits", "inside the pairing limits only"])
def test_a_small_lump_inside_the_box_of_the_large_one_is_kept(make_bundle, small):
    """The large lump alone agrees with the body within the pairing limits, and the two lumps together agree better."""
    large, pin = Box(0, 0, 0, 100, 100, 100), Box(10, 10, 10, 10 + small, 10 + small, 10 + small)
    _, _, bodies = run(make_bundle, [lumped("ta", "A", large, pin)], [large, pin, FAR._replace(x0=200, x1=205)])
    assert sorted(bodies.sc_names("ta")) == ["A", "A (2)"]


def test_the_boxes_of_a_moved_component_are_compared_in_the_world(make_bundle, monkeypatch):
    shift = [1, 0, 0, 10, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    monkeypatch.setattr("fusion2solidcraft.item_component.moved_placement", lambda *a: shift)
    moved = [b._replace(x0=b.x0 + 100, x1=b.x1 + 100) for b in (LEFT, RIGHT)]
    _, _, bodies = run(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], moved)
    assert sorted(bodies.sc_names("ta")) == ["A", "A (2)"]


def test_a_lump_name_is_taken_for_every_other_body():
    bodies = BodyMap()
    bodies.bind("ta", "A")
    bodies.set_lumps("ta", ["A (2)"])
    assert bodies.bind("tb", "A") == "A (3)"
    bodies.assign("tc", "A (2)", "C")
    assert bodies.sc_names("ta") == ["A"]


def test_a_remove_takes_every_lump(make_bundle):
    ctx, session, bodies = run(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], [LEFT, RIGHT])
    ctx.feature = {"index": 4, "name": "Remove1", "type": "Remove", "properties": {},
                   "picks": [{"kind": "body", "role": "item", "token": "ta", "name": "A"}]}
    assert map_remove(ctx)[0]["params"]["bodies"] == ["A", "A (2)"]
    assert not bodies.has("ta")


def test_a_combine_uses_every_lump_of_a_tool_body(make_bundle):
    ctx, _, _ = run(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], [LEFT, RIGHT])
    ctx.bodies.bind("to", "Other")
    ctx.feature = {"index": 4, "name": "Combine1", "type": "Combine",
                   "properties": {"operation": "Join", "is_keep_tool_bodies": False, "is_new_component": False},
                   "picks": [{"kind": "body", "role": "target", "token": "to", "name": "Other"},
                             {"kind": "body", "role": "tools", "token": "ta", "name": "A"}]}
    assert map_combine(ctx)[0]["params"]["tools"] == ["A", "A (2)"]
