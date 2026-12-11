"""The probe of a join split: which extrudes it runs on and how it fails."""

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.mcp_client import McpError, McpServerExited
from scbundles import extrude_feature
from scshapes import Box, box_cm
from extrude_support import context, participant
from test_extrude_join_split import PICKS, join_context, plate_session, steps


def test_a_single_profile_is_not_probed(make_bundle):
    session = plate_session(touching=set())
    result = steps(join_context(make_bundle, session, picks=PICKS[:1]))
    assert [s["params"]["profiles"] for s in result] == [[0]]
    assert not session.calls("batch")


@pytest.mark.parametrize("operation, op", [("Cut", "cut"), ("Intersect", "intersect"), ("NewBody", "new")])
def test_only_a_join_is_probed(make_bundle, operation, op):
    session = plate_session(touching=set())
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", operation, picks=PICKS + [participant("t1", "Plate")])
    result = steps(context(make_bundle, feature, [], bodies=bodies, session=session))
    assert [s["params"]["operation"] for s in result] == [op]
    assert not session.calls("batch")


def test_a_measure_without_shell_counts_is_not_probed(make_bundle):
    session = plate_session(touching={0})
    session.bodies["Plate"] = {}
    result = steps(join_context(make_bundle, session))
    assert [s["params"]["operation"] for s in result] == ["join"]
    assert not session.calls("batch")


def test_a_refused_probe_keeps_the_one_join_and_restores(make_bundle):
    session = plate_session(touching={0})
    session.fail["solid.extrude"] = lambda params: True
    result = steps(join_context(make_bundle, session))
    assert [s["params"]["operation"] for s in result] == ["join"]
    assert [c[1] for c in session.calls("checkpoint")] == [c[1] for c in session.calls("restore")]


def test_a_stopped_server_is_not_hidden_and_not_asked_to_restore(make_bundle):
    session = plate_session(touching={0})
    session.fail["solid.extrude"] = lambda params: McpServerExited("the MCP server exited")
    with pytest.raises(McpServerExited):
        steps(join_context(make_bundle, session))
    assert not session.calls("restore")


def test_a_refused_measure_keeps_the_one_join(make_bundle):
    session = plate_session(touching={0})

    def refused(bodies=None):
        raise McpError("refused by the fake")

    session.measure = refused
    result = steps(join_context(make_bundle, session))
    assert [s["params"]["operation"] for s in result] == ["join"]


def test_a_refused_checkpoint_keeps_the_one_join(make_bundle):
    session = plate_session(touching={0})

    def refused(name):
        raise McpError("refused by the fake")

    session.checkpoint = refused
    result = steps(join_context(make_bundle, session))
    assert [s["params"]["operation"] for s in result] == ["join"]


def test_all_bodies_touched_joins_are_probed_too(make_bundle):
    session = plate_session(touching={0, 1})
    feature = extrude_feature(1, "Extrude1", "Join", picks=PICKS)
    result = steps(context(make_bundle, feature, [], session=session))
    assert [(s["params"]["operation"], s["params"]["profiles"]) for s in result] == [("join", [0, 1]), ("new", [2])]
    assert result[0]["params"]["all_bodies_touched"] is True


def test_the_one_new_body_takes_the_name_of_the_fusion_body(make_bundle):
    result = [box_cm("t2", "Pin", Box(0, 0, 0, 1, 1, 1))]
    ctx = join_context(make_bundle, plate_session(touching={0, 2}), result)
    split = steps(ctx)[1]
    assert split["params"]["body_name"] == "Pin"


def test_several_new_bodies_are_left_to_the_shape_check(make_bundle):
    result = [box_cm("t2", "Pin", Box(0, 0, 0, 1, 1, 1)), box_cm("t3", "Pin2", Box(0, 0, 0, 1, 1, 1))]
    ctx = join_context(make_bundle, plate_session(touching={1}), result)
    new = steps(ctx)[1:]
    assert len(new) == 2 and all("body_name" not in s["params"] and "body_names" not in s["params"] for s in new)
