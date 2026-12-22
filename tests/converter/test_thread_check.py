"""The comparison of the thread that SolidCraft makes with Fusion's thread."""
import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mcp_client import McpError
from thread_support import context, feature, mapped, refuse_steps


def test_the_check_of_the_thread_leaves_the_design_as_it_was(make_bundle):
    ctx = context(make_bundle, feature())
    mapped(ctx)
    assert [c[0] for c in ctx.session.log if c[0] in ("checkpoint", "batch", "restore")] == ["checkpoint", "batch", "restore"]


def test_a_thread_that_solidcraft_refuses_is_left_to_the_run(make_bundle):
    ctx = context(make_bundle, feature())
    refuse_steps(ctx)
    assert len(mapped(ctx)) == 1
    assert ctx.session.calls("restore")


def test_a_read_back_that_fails_for_another_reason_than_a_refusal_falls_back(make_bundle):
    ctx = context(make_bundle, feature())
    ctx.session.fail["solid.thread"] = lambda _params: McpError("the server lost the design")
    with pytest.raises(NotMapped) as caught:
        mapped(ctx)
    assert "read the thread back" in caught.value.reason
    assert ctx.session.calls("restore")


@pytest.mark.parametrize("change, words", [
    ({"hand": "left"}, "hand"),
    ({"internal": True}, "internal"),
    ({"pitch": 1.25}, "pitch"),
    ({"major_diameter": 8.0}, "diameter"),
    ({"end": 14.0}, "from 0 to 14 mm"),
    ({"body": "Other"}, "body"),
])
def test_a_thread_that_solidcraft_made_another_way_falls_back(make_bundle, change, words):
    ctx = context(make_bundle, feature())
    ctx.session.effects["solid.thread"].change = change
    with pytest.raises(NotMapped) as caught:
        mapped(ctx)
    assert words in caught.value.reason
    assert ctx.session.calls("restore")
