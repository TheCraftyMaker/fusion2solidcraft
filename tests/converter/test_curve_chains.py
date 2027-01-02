"""The chains of sketch curves, their free ends in the world and the way from an end to a body."""
import math
from types import SimpleNamespace

import pytest

from fusion2solidcraft.mappers.curve_chains import MAX_STEPS, FreeEnd, chains, free_ends, reach
from fusion2solidcraft.session import CMD_DISTANCE, SolidCraftSession

LINE = {"id": "c0", "type": "SketchLine", "geometry": {"start": [0, 0, 0], "end": [1, 0, 0]}}
# A quarter circle about (1, 1) that starts at the end of LINE and ends at (2, 1).
ARC = {"id": "c1", "type": "SketchArc", "geometry": {"center": [1, 1, 0], "radius": 1.0, "start": [1, 0, 0], "end": [2, 1, 0]}}
APART = {"id": "c2", "type": "SketchLine", "geometry": {"start": [5, 5, 0], "end": [6, 5, 0]}}
# Sketch x is world Y, sketch y is world Z, the normal is world X, and the origin is at (3, 0, 0) cm.
TURNED = [0, 0, 1, 3, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1]
END = FreeEnd([0, 0, 0], [1, 0, 0], [0, 1, 0])


def sketch_context(transform=TURNED):
    return SimpleNamespace(bundle=SimpleNamespace(sketch=lambda index: {"transform": transform}))


def body_context(distance):
    calls = []

    def distances(_body, points):
        calls.append(points)
        return [distance(p) for p in points]

    return SimpleNamespace(session=SimpleNamespace(distances=distances)), calls


def test_joined_curves_are_one_chain():
    assert chains([LINE, ARC, APART]) == [[LINE, ARC], [APART]]


def test_the_free_ends_of_a_line_and_an_arc_on_a_turned_sketch():
    start, end = free_ends(sketch_context(), 0, [LINE, ARC])
    assert start.point == pytest.approx([30, 0, 0]) and start.outward == pytest.approx([0, -1, 0])
    assert end.point == pytest.approx([30, 20, 10]) and end.outward == pytest.approx([0, 0, 1], abs=0.01)
    assert [abs(x) for x in start.sideways] == pytest.approx([0, 0, 1])


def test_a_circle_has_no_free_ends():
    circle = {"id": "c0", "type": "SketchCircle", "geometry": {"center": [0, 0, 0], "radius": 1.0}}
    assert not free_ends(sketch_context(), 0, [circle])


def test_the_far_side_of_the_band_decides_the_reach_at_an_oblique_wall():
    """The wall is the plane x + y = 10. The side of the band at y = -1 gets there last, at x = 11."""
    ctx, _ = body_context(lambda p: max(0.0, (10 - p[0] - p[1]) / math.sqrt(2)))
    assert reach(ctx, "Body1", END, 1.0, 50.0) == pytest.approx(11.0, abs=0.002)


def test_an_end_that_goes_away_from_the_body_stops_at_the_limit():
    ctx, calls = body_context(lambda p: p[0] + 1)
    assert reach(ctx, "Body1", END, 1.0, 50.0) is None
    assert len(calls) < 10


def test_an_end_that_passes_along_the_body_stops_after_the_last_step():
    ctx, calls = body_context(lambda p: 0.01)
    assert reach(ctx, "Body1", END, 1.0, 50.0) is None
    assert len(calls) == MAX_STEPS


def test_the_session_reads_the_distance_of_each_point(monkeypatch):
    session = SolidCraftSession.__new__(SolidCraftSession)
    sent = []
    monkeypatch.setattr(session, "_command", lambda command, params: sent.append((command, params)) or {
        "results": [{"distance_mm": 2.5}, {"distance_mm": -1.0}]}, raising=False)
    assert session.distances("Body1", [[0, 0, 0], [1, 0, 0]]) == [2.5, -1.0]
    assert sent == [(CMD_DISTANCE, {"body": "Body1", "points": [[0, 0, 0], [1, 0, 0]]})]
