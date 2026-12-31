"""Curve ends that are one sketch point, and the curves whose ids show only in the built sketch."""
from fusion2solidcraft.sketch_late import find_curves, moved, point_names
from sketch_fixtures import built, params_of
from sketch_records import PMAP, curve, sketch


def corner(**extra):
    record = sketch([curve("a", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}),
                     curve("b", "SketchLine", {"start": [1, 1, 0], "end": [1, 0, 0]})])
    record.update(extra)
    return record


def lines(record, join=True):
    return [p["points"] for p in params_of(built(record, PMAP, join=join), "sketch.line")]


APART = [[[0.0, 0.0], [10.0, 0.0]], [[10.0, 10.0], [10.0, 0.0]]]


def test_ends_that_are_one_point_name_the_point_drawn_first():
    assert lines(corner(joined=[["a.end", "b.end"]])) == [APART[0], [[10.0, 10.0], "f_a.end"]]


def test_a_record_that_joins_no_ends_keeps_them_apart():
    assert lines(corner(joined=[])) == APART


def test_a_record_without_joined_ends_joins_the_ends_at_one_place():
    assert lines(corner()) == [APART[0], [[10.0, 10.0], "f_a.end"]]
    assert lines(corner(), join=False) == APART


LINE = curve("a", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]})
ARC = curve("b", "SketchArc", {"center": [0, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0], "normal": [0, 0, -1]})
SEEN_LINE = {"id": "l4", "type": "line", "start": "p2", "end": "p1", "start_at": [10, 0], "end_at": [0, 0]}
SEEN_ARC = {"id": "a2", "type": "arc", "center": "p5", "start": "p6", "end": "p7", "center_at": [0, 0], "start_at": [0, 10],
            "end_at": [10, 0]}


def test_a_line_is_found_in_either_direction_with_its_points():
    found = find_curves({"curves": [SEEN_ARC, SEEN_LINE]}, {"a": LINE}, ["a"], [])
    assert found == {"a": SEEN_LINE}
    assert point_names(LINE, SEEN_LINE) == {"start": "p1", "end": "p2"}


def test_a_clockwise_arc_is_found_counterclockwise():
    assert find_curves({"curves": [SEEN_ARC]}, {"b": ARC}, ["b"], []) == {"b": SEEN_ARC}
    assert point_names(ARC, SEEN_ARC) == {"center": "p5", "start": "p7", "end": "p6"}


def test_a_curve_with_two_matches_or_a_taken_one_is_not_found():
    twin = dict(SEEN_LINE, id="l5")
    assert find_curves({"curves": [SEEN_LINE, twin]}, {"a": LINE}, ["a"], []) == {}
    assert find_curves({"curves": [SEEN_LINE, twin]}, {"a": LINE}, ["a"], ["l4"]) == {"a": twin}


def test_moved_compares_the_points_of_two_replies():
    before = {"points": [{"id": "p1", "at": [0, 0]}]}
    assert not moved(before, {"points": [{"id": "p1", "at": [0, 1e-5]}]})
    assert moved(before, {"points": [{"id": "p1", "at": [0, 0.1]}]})
