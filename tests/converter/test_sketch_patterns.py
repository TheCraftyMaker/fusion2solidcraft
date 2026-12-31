"""Rectangular and circular sketch patterns, and the polygon constraint."""
import pytest

from fusion2solidcraft.sketch_late import find_curves
from sketch_fixtures import built, fixture_sketch, messages, params_of


@pytest.fixture
def grid():
    return fixture_sketch("sketch_patterns", 0)


def test_rectangular_patterns_by_spacing_and_by_extent(grid):
    made = built(*grid)
    assert params_of(made, "sketch.pattern.rectangular") == [
        {"entities": ["c1"], "count": "count", "direction": "f_c0", "spacing": "pitch"},
        {"entities": ["c2"], "count": 3, "distance1": "count_extent", "extent1": "20 mm",
         "count2": 2, "distance2": "count_extent", "extent2": "8 mm"},
    ]
    assert messages(made) == []


def test_the_copies_of_a_pattern_are_not_drawn_and_wait_for_their_ids(grid):
    record, params = grid
    made = built(record, params)
    copies = {c for con in record["constraints"] if "pattern" in con for c in con["pattern"]["created"]}
    assert len(params_of(made, "sketch.circle.center")) == 2
    assert copies and made.ids.pending == copies


def test_circular_patterns_turn_about_their_center():
    made = built(*fixture_sketch("sketch_patterns", 2))
    assert params_of(made, "sketch.pattern.circular") == [
        {"entities": ["c1"], "center": "origin", "count": "count", "angle": "360 deg"},
        {"entities": ["c2"], "center": "origin", "count": 3, "angle": "90 deg"},
    ]


def _first_pattern(record):
    return next(c for c in record["constraints"] if "pattern" in c)


def _forget(record):
    del _first_pattern(record)["pattern"]


def _suppress(record):
    _first_pattern(record)["pattern"]["suppressed"][0] = True


def _lose_a_copy(record):
    _first_pattern(record)["pattern"]["created"].pop()


@pytest.mark.parametrize("change, why", [(_forget, "export the design again"), (_suppress, "leave out an instance"),
                                         (_lose_a_copy, "another number of copies")])
def test_a_pattern_that_cannot_be_made_keeps_its_recorded_curves(grid, change, why):
    record, params = grid
    circles = sum(c["type"] == "SketchCircle" for c in record["curves"])
    whole = len(params_of(built(record, params), "sketch.circle.center"))
    copies = len(_first_pattern(record)["pattern"]["created"])
    change(record)
    made = built(record, params)
    assert len(params_of(made, "sketch.pattern.rectangular")) == 1
    assert len(params_of(made, "sketch.circle.center")) == whole + copies <= circles
    assert len(messages(made)) == 1 and why in messages(made)[0]


def test_a_refused_pattern_keeps_its_recorded_curves(grid):
    record, params = grid
    index = record["constraints"].index(_first_pattern(record))
    made = built(record, params, refused={("pattern", index): "no such count"})
    assert len(params_of(made, "sketch.pattern.rectangular")) == 1
    assert "no such count" in messages(made)[0]


def test_a_polygon_takes_the_sides_between_its_corners():
    record, params = fixture_sketch("sketch_patterns", 4)
    made = built(record, params)
    assert params_of(made, "sketch.constraint.polygon") == [{"lines": [f"f_c{n}" for n in range(6)]}]
    record["curves"].pop()
    assert "Polygon" in messages(built(record, params))[0]


def test_a_pattern_of_sketch_points_keeps_its_recorded_points(grid):
    record, params = grid
    pattern = _first_pattern(record)
    for name in pattern["pattern"]["created"]:
        record["curves"] = [c for c in record["curves"] if c["id"] != name]
        record["points"].append({"id": "q" + name, "geometry": [9, 9, 0]})
    pattern["pattern"]["created"] = ["q" + name for name in pattern["pattern"]["created"]]
    made = built(record, params)
    assert len(params_of(made, "sketch.pattern.rectangular")) == 1
    assert len(messages(made)) == 1 and "sketch point" in messages(made)[0]


def test_a_pattern_of_a_conic_keeps_its_recorded_curves(grid):
    record, params = grid
    conic = next(c for c in fixture_sketch("sketch_splines", 4)[0]["curves"] if "rho" in c["geometry"])
    copies = _first_pattern(record)["pattern"]["created"]
    record["curves"] = [{**conic, "id": c["id"]} if c["id"] in copies else c for c in record["curves"]]
    made = built(record, params)
    assert len(params_of(made, "sketch.pattern.rectangular")) == 1 and len(params_of(made, "sketch.conic")) == len(copies)
    assert len(messages(made)) == 1 and "cannot check" in messages(made)[0]


def test_an_ellipse_copy_must_have_the_recorded_direction():
    ellipse = {"id": "e", "type": "SketchEllipse", "geometry": {"center": [1, 0, 0], "major_axis": [0, 1, 0], "major_radius": 2,
                                                                "minor_radius": 1}}
    seen = {"id": "e1", "type": "ellipse", "center_at": [10, 0], "minor_radius": 10}
    along, against, across = ({"curves": [{**seen, "major_at": at}]} for at in ([10, 20], [10, -20], [30, 0]))
    assert find_curves(along, {"e": ellipse}, ["e"], []) and find_curves(against, {"e": ellipse}, ["e"], [])
    assert find_curves(across, {"e": ellipse}, ["e"], []) == {}
