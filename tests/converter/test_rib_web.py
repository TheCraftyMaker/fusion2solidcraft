"""The Rib and Web mappers."""
import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.mcp_client import McpError
from mapper_support import steps_of
from rib_web_support import FUSION_BODY, context, record, size

SUPPORT = {"start_mode": "support", "end_mode": "support"}


def refused(make_bundle, feature, message, **kw):
    with pytest.raises(NotMapped, match=message):
        MAPPERS[feature["type"]](context(make_bundle, feature, **kw))


def test_a_rib_is_one_step_along_its_chain(make_bundle):
    ctx = context(make_bundle, record("Rib"))
    assert steps_of(ctx, "Rib", ["solid.rib"]) == [
        {"name": "Rib1", "sketch": 7, "curves": ["sc0", "sc1"], "extend": True, "thickness": "2 mm",
         "participants": ["Body1"]}]
    assert ctx.shape_proven


def test_a_rib_takes_the_side_that_gives_fusions_shape(make_bundle):
    ctx = context(make_bundle, record("Rib"), accepts=lambda steps: steps[0]["params"].get("flip"))
    assert steps_of(ctx, "Rib", ["solid.rib"])[0]["flip"] is True


def test_a_rib_with_another_shape_on_both_sides_is_not_mapped(make_bundle):
    refused(make_bundle, record("Rib"), "no SolidCraft rib has the shape", accepts=lambda steps: False)


def test_the_depth_and_the_fillet_are_sent(make_bundle):
    feature = record("Rib", extent_type="Distance", depth=size("5 mm", 0.5, "Depth"),
                     fillet_radius=size("1 mm", 0.1, "Fillet"))
    params = steps_of(context(make_bundle, feature), "Rib", ["solid.rib"])[0]
    assert params["depth"] == "5 mm" and params["fillet"] == "1 mm"


@pytest.mark.parametrize("kind", ["Rib", "Web"])
@pytest.mark.parametrize("over, message", [
    ({"is_symmetric": False}, "one side of its curves"), ({"is_symmetric": None}, "is_symmetric"),
    ({"draft_angle": size("2 deg", 0.0349, "Draft")}, "draft angle"), ({"extent_type": 7}, "unknown extent type"),
    ({"extent_type": None}, "extent type"), ({"extent_type": "Distance"}, "depth"), ({"thickness": None}, "thickness"),
    ({"read_errors": ["depth: RuntimeError"]}, "could not read")])
def test_a_record_that_solidcraft_cannot_carry_is_not_mapped(make_bundle, kind, over, message):
    refused(make_bundle, record(kind, **over), message)


def test_a_draft_angle_of_zero_is_no_draft(make_bundle):
    feature = record("Rib", draft_angle=size("0 deg", 0.0, "Draft"))
    assert "draft" not in steps_of(context(make_bundle, feature), "Rib", ["solid.rib"])[0]


@pytest.mark.parametrize("bodies", [[], [FUSION_BODY, dict(FUSION_BODY, token="t2")], [dict(FUSION_BODY, token="t2")]])
def test_a_result_that_does_not_give_the_joined_body_is_not_mapped(make_bundle, bodies):
    refused(make_bundle, record("Rib"), "one body that the rib joins", bodies=bodies)


def test_a_web_of_single_curves_is_one_solid_web_with_ends_on_the_body(make_bundle):
    params = steps_of(context(make_bundle, record("Web", ["c0", "c2"])), "Web", ["solid.web"])[0]
    assert params == {"name": "Web1", "sketch": 7, "direction": "normal", "curves": ["sc0", "sc2"],
                      "thickness": "2 mm", "participants": ["Body1"], **SUPPORT}


def test_a_web_that_is_not_extended_keeps_the_ends_of_its_curves(make_bundle):
    params = steps_of(context(make_bundle, record("Web", ["c2"], is_extended=False)), "Web", ["solid.web"])[0]
    assert not {"start_mode", "end_mode", "extend"} & set(params)


def test_a_web_with_a_chain_is_one_step_for_each_chain(make_bundle):
    ctx = context(make_bundle, record("Web", ["c0", "c1", "c2"]))
    chain, single = steps_of(ctx, "Web", ["solid.rib", "solid.web"])
    assert (chain["name"], chain["curves"], chain["direction"]) == ("Web1", ["sc0", "sc1"], "normal")
    assert (single["name"], single["curves"]) == ("Web1 (2)", ["sc2"])
    assert not ctx.warnings


def test_a_web_whose_support_ends_leave_a_gap_runs_into_the_walls(make_bundle):
    """The walls are at x = 0 and x = 40 mm. The chain runs from 10 to 30, the single curve from 15 to 35."""
    ctx = context(make_bundle, record("Web", ["c0", "c1", "c2"]),
                  accepts=lambda steps: steps[0]["params"].get("start_mode") == "distance")
    chain, single = steps_of(ctx, "Web", ["solid.rib", "solid.web"])
    assert (chain["start_offset"], chain["end_offset"]) == ("-10.1 mm", "-10.1 mm")
    assert (single["start_offset"], single["end_offset"]) == ("-15.1 mm", "-5.1 mm")
    assert "do not follow the walls" in ctx.warnings[0]


def test_the_walls_are_measured_only_when_the_support_ends_do_not_match(make_bundle):
    ctx = context(make_bundle, record("Web", ["c2"]))
    ctx.session.distances = lambda body, points: pytest.fail("measured")
    assert steps_of(ctx, "Web", ["solid.web"])[0]["end_mode"] == "support"


def test_a_web_whose_walls_solidcraft_does_not_measure_is_not_mapped(make_bundle):
    def distances(_body, _points):
        raise McpError("refused")

    ctx = context(make_bundle, record("Web", ["c2"]), accepts=lambda steps: False)
    ctx.session.distances = distances
    with pytest.raises(NotMapped, match="no SolidCraft web has the shape"):
        MAPPERS["Web"](ctx)
