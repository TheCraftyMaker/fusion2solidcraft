"""The shape check cannot tell one cosmetic thread from another, so each thread is read back from the SolidCraft design and
compared with what make_thread.py and make_thread_internal.py ask for."""
from typing import NamedTuple

import pytest

from face_ops_support import FIXTURES
from sclive import assert_fusions_shape, converted_live

PITCH_BSP = 25.4 / 14


class Thread(NamedTuple):
    low: list
    high: list
    hand: str = "right"
    pitch: float = 1.0
    major: float = 6.0
    internal: bool = False


def along_z(x, start, end, y=0.0):
    return Thread([x, y, start], [x, y, end])


# The two ends (mm), hand, pitch, major diameter and side of each thread, by the body that holds it.
THREADS = {
    "thread": [
        along_z(0, 0, 20),
        along_z(20, 2, 10)._replace(hand="left"),
        along_z(40, 14, 20),
        along_z(60, 0, 20)._replace(pitch=1.27, major=6.35),
        along_z(80, 0, 20)._replace(pitch=0.75),
        along_z(110, 0, 20)._replace(pitch=PITCH_BSP, major=20.955),
        Thread([140, 13, 0], [140, 19, 0]),
        along_z(160, 0, 20),
        along_z(180, 0, 20),
    ],
    "thread_internal": [
        along_z(10, 0, 10, y=10)._replace(internal=True),
        along_z(50, 3, 8, y=10)._replace(internal=True),
        along_z(90, 5, 10, y=10)._replace(internal=True),
    ],
}


def read_back(session):
    reply = session.batch([{"command": "model.threads", "params": {}}])
    found = []
    for t in reply[0]["threads"]:
        ends = [[p + a * t[key] for p, a in zip(t["axis_point"], t["axis"])] for key in ("start", "end")]
        low, high = sorted([[round(v, 2) + 0.0 for v in end] for end in ends])
        found.append((low, high, t["hand"], t["pitch"], t["major_diameter"], t["internal"]))
    return sorted(found)


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", sorted(THREADS))
def test_live_cosmetic_threads_are_the_ones_fusion_has(solidcraft_cli, name):
    path = str(FIXTURES / (name + ".fusion-bundle"))
    with converted_live(solidcraft_cli, path) as (session, report):
        assert not [i for i in report.items if i["status"] == "fallback"], report.items
        found, want = read_back(session), sorted(THREADS[name])
        assert [f[:3] + f[5:] for f in found] == [w[:3] + w[5:] for w in want]
        for made, expected in zip(found, want):
            assert made[3:5] == pytest.approx(expected[3:5]), (made, expected)
        assert_fusions_shape(session, path)
