"""The second batch, for the constraints on curves whose ids show only in the built sketch."""
import pytest

from fusion2solidcraft.mcp_client import McpError
from fusion2solidcraft.session import StepFailed
from fusion2solidcraft.sketch_late import LATE_GUARD
from refusal_support import convert, refusing
from sketch_records import loop_offset_sketch

INNER = {"id": "l9", "type": "line", "start": "p1", "end": "p2", "start_at": [3.0, 3.0], "end_at": [37.0, 3.0]}


def offset_session(refuses=lambda step: False):
    session = refusing("no", refuses)
    session.effects["sketch.offset"] = lambda s, params: {"created": ["l1", "l2", "l3", "l9"]}
    session.inspected["Sketch1"] = {"curves": [INNER], "points": [{"id": "p1", "at": [3.0, 3.0]}]}
    return session


def late(session):
    return [c[1] for c in session.calls("batch") if c[1][0]["command"] == "sketch.edit"]


def test_a_constraint_on_an_offset_curve_follows_in_a_second_batch(make_bundle):
    session = offset_session()
    losses, _ = convert(make_bundle, loop_offset_sketch([]), session)
    assert [s["command"] for s in late(session)[0]] == ["sketch.edit", "sketch.constraint.horizontal", "sketch.finish"]
    assert late(session)[0][1]["params"] == {"line": "l9"}
    assert losses == [] and session._snapshots == {}


def test_a_refused_late_constraint_is_a_loss(make_bundle):
    session = offset_session(lambda s: s["command"] == "sketch.constraint.horizontal")
    losses, _ = convert(make_bundle, loop_offset_sketch([]), session)
    assert late(session) == [] and len(losses) == 1 and "sketch.constraint.horizontal" in losses[0]
    assert session._snapshots == {}


def test_late_constraints_that_move_the_sketch_are_taken_back(make_bundle):
    session = offset_session()
    replies = [[3.0, 3.0], [3.0, 3.0], [3.0, 4.0]]

    def inspect(name):
        at = replies.pop(0) if len(replies) > 1 else replies[0]
        return {"curves": [INNER], "points": [{"id": "p1", "at": at}]}

    session.sketch_inspect = inspect
    losses, _ = convert(make_bundle, loop_offset_sketch([]), session)
    assert any("moves the sketch" in m for m in losses)
    assert LATE_GUARD in [c[1] for c in session.calls("restore")]


@pytest.mark.parametrize("error", [McpError("no reply"), KeyError("start_at")])
def test_a_built_sketch_that_cannot_be_read_stays(make_bundle, error):
    session = offset_session()

    def inspect(name):
        raise error

    session.sketch_inspect = inspect
    losses, steps = convert(make_bundle, loop_offset_sketch([]), session)
    assert steps and len(losses) == 1 and "Horizontal" in losses[0] and session._snapshots == {}


def test_a_failed_second_batch_leaves_the_built_sketch(make_bundle):
    session = offset_session()
    plain = session.batch

    def batch(steps):
        if steps[0]["command"] == "sketch.edit":
            raise McpError("bad reply")
        return plain(steps)

    session.batch = batch
    losses, steps = convert(make_bundle, loop_offset_sketch([]), session)
    assert steps and len(losses) == 1 and "bad reply" in losses[0] and session._snapshots == {}


def test_a_second_batch_that_the_mapper_cannot_make_leaves_the_built_sketch(make_bundle, monkeypatch):
    def broken(self, out):
        raise KeyError("odd")

    monkeypatch.setattr("fusion2solidcraft.sketch_constraints.ConstraintMapper.map_late", broken)
    losses, steps = convert(make_bundle, loop_offset_sketch([]), offset_session())
    assert steps and len(losses) == 1 and "KeyError" in losses[0]


def test_a_late_dimension_that_is_already_determined_becomes_driven(make_bundle):
    record = loop_offset_sketch([])
    record["constraints"] = [c for c in record["constraints"] if c["type"] == "Offset"]
    record["dimensions"].append({"type": "Linear", "entities": ["oa.start", "oa.end"], "expression": "34 mm", "value": 3.4,
                                 "orientation": "aligned"})
    session = offset_session(lambda s: s["command"] == "sketch.dimension" and "value" in s["params"])
    batch = session.batch

    def determined(steps):
        try:
            return batch(steps)
        except StepFailed as err:
            raise StepFailed(err.step, "already determined by other constraints") from err

    session.batch = determined
    losses, _ = convert(make_bundle, record, session)
    assert [s["params"].get("driven") for s in late(session)[-1] if s["command"] == "sketch.dimension"] == [True]
    assert len(losses) == 1 and "already determined" in losses[0]
