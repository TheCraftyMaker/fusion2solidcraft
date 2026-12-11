"""Shape deviation from inspect.compare, and the version floor of the session."""

import json
from pathlib import Path

import pytest

from fusion2solidcraft.mcp_client import McpError, McpServerExited
from fusion2solidcraft.session import check_version, open_session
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
    finally:
        session.close()
