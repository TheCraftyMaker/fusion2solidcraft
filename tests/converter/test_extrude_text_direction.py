"""An extrude runs as in Fusion when SolidCraft builds its sketch turned over."""
from types import SimpleNamespace

import pytest

from fusion2solidcraft.mappers.extrude_direction import along_recorded
from extrude_support import text_box_sketch


def context(picks, counterclockwise=False):
    """A context on a sketch with a text in a box. The box turns clockwise, so the text faces the back of the sketch."""
    sketch = text_box_sketch()
    if counterclockwise:
        for c in sketch["curves"][:4]:
            c["geometry"]["start"][1] *= -1
            c["geometry"]["end"][1] *= -1
    return SimpleNamespace(bundle=SimpleNamespace(sketch=lambda n: sketch), feature={"picks": picks})


TEXT = {"kind": "sketch_curve", "sketch_index": 0, "curve_id": "c4", "role": "profile"}
REGION = {"kind": "profile", "sketch_index": 0, "role": "profile"}


def test_a_text_that_faces_the_back_goes_along_the_built_normal():
    assert along_recorded(context([TEXT]), TEXT, {"distance": "1 mm"}) == {"distance": "1 mm"}


def test_a_region_of_a_sketch_that_is_built_turned_over_goes_the_other_way():
    assert along_recorded(context([REGION]), REGION, {"distance": "1 mm", "start_offset": "2 mm"}) == {
        "distance": "1 mm", "start_offset": "-(2 mm)", "direction": "negative"}


@pytest.mark.parametrize("params, expected", [
    ({"through_all": True, "direction": "negative"}, {"through_all": True}),
    ({"distance": "1 mm", "direction": "symmetric"}, {"distance": "1 mm", "direction": "symmetric"}),
    ({"to": [1, 2, 3]}, {"to": [1, 2, 3]}),
    ({"distance": "1 mm", "from": [1, 2, 3], "start_offset": "2 mm"},
     {"distance": "1 mm", "from": [1, 2, 3], "start_offset": "2 mm", "direction": "negative"}),
])
def test_the_other_extents(params, expected):
    assert along_recorded(context([REGION]), REGION, params) == expected


def test_a_sketch_in_its_recorded_frame_changes_nothing():
    ctx = context([TEXT], counterclockwise=True)
    assert along_recorded(ctx, TEXT, {"distance": "1 mm"}) == {"distance": "1 mm"}
    assert along_recorded(ctx, REGION, {"distance": "1 mm"}) == {"distance": "1 mm"}
