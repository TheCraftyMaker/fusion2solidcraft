"""Shape deviation from inspect.compare, and the version floor of the session."""

import json
from pathlib import Path

import pytest

from fusion2solidcraft.mcp_client import McpError, McpServerExited
from fusion2solidcraft.launch import check_version, open_session
from fusion2solidcraft.shape import TOLERANCE_MM, Deviation, Undecided, deviation

REPLY = json.loads((Path(__file__).parent / "fixtures" / "inspect_compare_reply.json").read_text(encoding="utf-8"))


class Answering:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def compare(self, a, b, tolerance_mm):
        self.calls.append((a, b, tolerance_mm))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_deviation_reads_reply():
    session = Answering(REPLY)
    assert deviation(session, "A", "B") == Deviation(max_mm=pytest.approx(0.3), identical=False)
    assert session.calls == [("A", "B", TOLERANCE_MM)]
    same = dict(REPLY, deviation=dict(REPLY["deviation"], max_mm=2e-15), identical=True)
    assert deviation(Answering(same), "A", "C") == Deviation(max_mm=2e-15, identical=True)


@pytest.mark.parametrize("reply", [{}, {"identical": True}, {"deviation": {}}, {"deviation": {"max_mm": None}},
                                   {"deviation": {"max_mm": "far"}}, {"deviation": [1.0]}, None,
                                   {"deviation": {"max_mm": float("nan")}}, {"deviation": {"max_mm": float("inf")}},
                                   {"deviation": {"max_mm": float("-inf")}}, {"deviation": {"max_mm": -0.5}}])
def test_deviation_undecided_without_number(reply):
    with pytest.raises(Undecided):
        deviation(Answering(reply), "A", "B")


def test_a_refused_compare_is_undecided_and_a_dead_server_is_not():
    with pytest.raises(Undecided, match="kernel failure"):
        deviation(Answering(McpError("kernel failure")), "A", "B")
    with pytest.raises(McpServerExited):
        deviation(Answering(McpServerExited("the MCP server exited")), "A", "B")


class AnsweringByTolerance:
    """Replies by the tolerance of the compare: (max_mm, sampled area of A, sampled area of B). The exact area is 100 mm2.
    An exception takes the place of a reply."""

    def __init__(self, replies):
        self.replies = replies
        self.tolerances = []

    def compare(self, _a, _b, tolerance_mm):
        self.tolerances.append(tolerance_mm)
        found = self.replies[tolerance_mm]
        if isinstance(found, Exception):
            raise found
        largest, area_a, area_b = found
        return {"a": {"area_mm2": 100.0}, "b": {"area_mm2": 100.0}, "identical": largest <= tolerance_mm,
                "deviation": {"max_mm": largest, "a_to_b": {"area_mm2": area_a}, "b_to_a": {"area_mm2": area_b}}}


def test_a_faulty_mesh_is_compared_again_with_a_finer_one():
    session = AnsweringByTolerance({0.01: (1.0, 99.3, 98.8), 0.008: (0.0001, 100.01, 100.0)})
    assert deviation(session, "A", "B") == Deviation(max_mm=0.0001, identical=True)
    assert session.tolerances == [0.01, 0.008]


def test_a_finer_compare_keeps_the_limit():
    session = AnsweringByTolerance({0.01: (1.0, 99.3, 98.8), 0.008: (0.009, 100.0, 100.0)})
    assert deviation(session, "A", "B") == Deviation(max_mm=0.009, identical=True)
    session = AnsweringByTolerance({0.01: (1.0, 99.3, 98.8), 0.008: (0.011, 100.0, 100.0)})
    assert deviation(session, "A", "B") == Deviation(max_mm=0.011, identical=False)
    assert session.tolerances == [0.01, 0.008]


def test_a_small_deviation_on_a_faulty_finer_mesh_proves_nothing():
    session = AnsweringByTolerance({0.01: (1.0, 99.3, 98.8), 0.008: (0.0001, 99.4, 100.0), 0.005: (0.0001, 100.0, 99.4),
                                    0.002: (0.0001, 100.6, 100.0)})
    assert deviation(session, "A", "B") == Deviation(max_mm=1.0, identical=False)
    assert session.tolerances == [0.01, 0.008, 0.005, 0.002]


def test_a_refused_finer_compare_gives_way_to_the_next():
    session = AnsweringByTolerance({0.01: (1.0, 99.3, 98.8), 0.008: McpError("kernel failure"), 0.005: (0.0001, 100.0, 100.0)})
    assert deviation(session, "A", "B").max_mm == 0.0001
    session = AnsweringByTolerance({0.01: (1.0, 99.3, 98.8), 0.008: McpServerExited("the MCP server exited")})
    with pytest.raises(McpServerExited):
        deviation(session, "A", "B")


def test_a_difference_on_a_good_mesh_is_not_compared_again():
    session = AnsweringByTolerance({0.01: (1.0, 100.05, 99.95)})
    assert deviation(session, "A", "B") == Deviation(max_mm=1.0, identical=False)
    assert session.tolerances == [0.01]


def test_the_mesh_area_may_differ_by_a_thousandth():
    session = AnsweringByTolerance({0.01: (1.0, 100.2, 100.0), 0.008: (0.0001, 99.8, 100.0), 0.005: (0.0002, 99.95, 100.05)})
    assert deviation(session, "A", "B").max_mm == 0.0002
    assert session.tolerances == [0.01, 0.008, 0.005]


def test_a_reply_without_the_area_of_the_mesh_decides_nothing_new():
    session = Answering({"deviation": {"max_mm": 1.0}, "a": {"area_mm2": 100.0}, "b": {"area_mm2": 100.0}})
    assert deviation(session, "A", "B").max_mm == 1.0
    assert len(session.calls) == 1


def test_session_refuses_old_version():
    with pytest.raises(McpError, match=r"0\.60\.1"):
        check_version("solidcraft-cli 0.59.0")
    with pytest.raises(McpError, match=r"0\.60\.1"):
        check_version("solidcraft-cli")


@pytest.mark.parametrize("text", ["solidcraft-cli 0.60.1", "solidcraft-cli 0.60.2\n", "solidcraft-cli 0.61.0",
                                  "solidcraft-cli 1.0.0", "solidcraft-cli 0.100.0"])
def test_session_accepts_the_floor_and_newer(text):
    check_version(text)


# --- live ------------------------------------------------------------------------------------------------------------

def _notched(name, notch_x):
    """A 20 x 20 x 10 mm plate with a 6 x 6 mm notch through one corner, at x = notch_x."""
    return [
        {"command": "solid.box", "params": {"length": 20, "width": 20, "height": 10, "body_name": name}},
        {"command": "solid.box", "params": {"length": 6, "width": 6, "height": 10, "corner": [notch_x, 0, 0],
                                            "operation": "cut", "targets": [name]}},
    ]


@pytest.mark.solidcraft
def test_shape_compare_fails_mirrored_notch(solidcraft_cli):
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch(_notched("Left", 0) + _notched("Right", 14))
        left, right = session.measure(["Left", "Right"])["bodies"]
        for key in ("volume_mm3", "area_mm2", "bbox"):
            assert left[key] == pytest.approx(right[key])
        result = deviation(session, "Left", "Right")
        assert result.identical is False
        assert result.max_mm > 10 * TOLERANCE_MM
    finally:
        session.close()


@pytest.mark.solidcraft
def test_shape_compare_passes_same_box(solidcraft_cli):
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch([{"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "body_name": name}}
                       for name in ("A", "B")])
        result = deviation(session, "A", "B")
        assert result.identical is True
        assert result.max_mm <= TOLERANCE_MM
        reply = session.compare("A", "B", TOLERANCE_MM)
        assert [reply["a"]["area_mm2"], reply["deviation"]["a_to_b"]["area_mm2"]] == pytest.approx([600, 600])
        assert [reply["b"]["area_mm2"], reply["deviation"]["b_to_a"]["area_mm2"]] == pytest.approx([600, 600])
    finally:
        session.close()
