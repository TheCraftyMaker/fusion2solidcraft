"""Sketch text: the sketch.text step, the link of its letters, the turned frame and the centring of the ink."""

import math

import pytest

from fusion2solidcraft.sketches import sketch_build
from fusion2solidcraft.sketch_text import TEXT_MARK, turned_over
from fusion2solidcraft.sketch_text_fit import centring_step, ink_shift, link_ids
from extrude_support import text_box_sketch
from scbundles import timeline_item
from sketch_records import PMAP


def text_steps(sketch):
    steps, losses, ids = sketch_build(0, sketch, PMAP)
    return [s for s in steps if s["command"] == "sketch.text"], losses, ids


def test_text_is_centred_on_its_box():
    steps, losses, _ = text_steps(text_box_sketch())
    assert losses == []
    assert steps == [{"command": "sketch.text", "params": {
        "text": "AB", "at": [15.0, 12.5], "height": 4.0, "angle": 0.0, "font": "Arial Black",
        "align": "center", "vertical_align": "middle"}}]


def test_text_angle_is_in_degrees():
    sketch = text_box_sketch(angle=math.pi / 6)
    box = sketch["curves"]
    # The box turns with the text, so its left side is perpendicular to the text direction.
    c, s = math.cos(math.pi / 6), math.sin(math.pi / 6)
    pts = [(0.0, 0.0), (1.0, 0.0), (1.0, -0.5), (0.0, -0.5)]
    pts = [(1.0 + x * c - y * s, -1.0 + x * s + y * c) for x, y in pts]
    for n in range(4):
        box[n]["geometry"] = {"start": [*pts[n], 0.0], "end": [*pts[(n + 1) % 4], 0.0]}
    middle = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
    steps, losses, _ = text_steps(sketch)
    assert losses == [] and steps[0]["params"]["angle"] == pytest.approx(-30.0)
    assert steps[0]["params"]["at"] == pytest.approx([middle[0] * 10, -middle[1] * 10])


def test_text_without_a_box_is_a_loss():
    sketch = text_box_sketch()
    sketch["curves"] = [c for c in sketch["curves"] if c["id"] == "c4"]
    steps, losses, ids = text_steps(sketch)
    assert steps == [] and "c4" not in ids
    assert len(losses) == 1 and "position" in losses[0].message


def test_text_with_a_box_that_is_not_a_rectangle_is_a_loss():
    sketch = text_box_sketch()
    sketch["curves"][3]["geometry"]["end"] = [1.2, -1.0, 0.0]
    steps, losses, _ = text_steps(sketch)
    assert steps == [] and len(losses) == 1


def inspected(*spans):
    return {"curves": [{"link": "j1", "start_at": [a, 0.0], "end_at": [b, 1.0]} for a, b in spans]
            + [{"link": "j2", "start_at": [90.0, 0.0], "end_at": [99.0, 0.0]}]}


def test_ink_shift_is_the_distance_from_the_ink_middle_to_the_box_middle():
    step = {"command": "sketch.text", "params": {"at": [15.0, -12.5], "angle": 0.0}}
    assert ink_shift(inspected((12.0, 13.0), (13.5, 17.0)), "j1", step) == pytest.approx(0.5)
    assert ink_shift({"curves": []}, "j1", step) == 0.0


def test_ink_shift_follows_the_text_direction():
    step = {"command": "sketch.text", "params": {"at": [0.0, 0.0], "angle": 90.0}}
    reply = {"curves": [{"link": "j1", "start_at": [5.0, 2.0], "end_at": [5.0, 6.0]}]}
    assert ink_shift(reply, "j1", step) == pytest.approx(-4.0)
    moved = centring_step("S", "j1", step, -4.0)
    assert moved["command"] == "sketch.edit_text" and moved["params"]["link"] == "j1"
    assert moved["params"]["at"] == pytest.approx([0.0, -4.0]) and moved["params"]["sketch"] == "S"


def test_text_curve_has_a_mark_until_solidcraft_names_its_link():
    _, _, ids = text_steps(text_box_sketch())
    assert ids["c4"] == TEXT_MARK + "0"
    steps = [{"command": "sketch.create"}, {"command": "sketch.text"}]
    assert link_ids(ids, steps, [{}, {"link": "j7"}])["c4"] == "j7"


def test_link_ids_drops_a_text_without_a_link():
    ids = {"c4": TEXT_MARK + "0", "c0": "f_c0"}
    assert link_ids(ids, [{"command": "sketch.text"}], [{}]) == {"c0": "f_c0"}


def test_text_is_moved_by_its_ink_shift_after_the_sketch_is_built(make_bundle):
    from convert_support import fake, run
    session = fake()
    session.effects["sketch.text"] = lambda s, params: {"link": "j1"}
    session.inspected["Sketch1"] = {"curves": [{"link": "j1", "start_at": [10.0, 0.0], "end_at": [18.0, 0.0]}]}
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch")], sketches={0: text_box_sketch()})
    report, _ = run(path, session)
    edits = [c[1] for c in session.calls("batch") if c[1][0]["command"] == "sketch.edit"]
    assert len(edits) == 1
    assert [s["command"] for s in edits[0]] == ["sketch.edit", "sketch.edit_text", "sketch.finish"]
    assert edits[0][0]["params"] == {"sketch": "Sketch1"}
    assert edits[0][1]["params"] == {"sketch": "Sketch1", "link": "j1", "at": [16.0, 12.5]}
    assert not [w for w in report.warnings if "text" in w]


def test_text_that_is_centred_already_is_not_moved(make_bundle):
    from convert_support import fake, run
    session = fake()
    session.effects["sketch.text"] = lambda s, params: {"link": "j1"}
    session.inspected["Sketch1"] = {"curves": [{"link": "j1", "start_at": [11.0, 0.0], "end_at": [19.0, 0.0]}]}
    run(make_bundle([timeline_item(0, "Sketch1", "Sketch")], sketches={0: text_box_sketch()}), session)
    assert not [c for c in session.calls("batch") if c[1][0]["command"] == "sketch.edit"]


def test_a_sketch_with_text_is_built_turned_over():
    """Fusion's letters are the ones that SolidCraft draws on a plane whose y axis is turned round: the sketch frame turns
    180 degrees about its x axis, and every curve keeps its place in the world."""
    sketch = text_box_sketch()
    sketch["curves"].append({"id": "a1", "type": "SketchArc", "construction": False, "reference": False,
                             "geometry": {"center": [3, 1, 0], "start": [4, 1, 0], "end": [3, 2, 0], "normal": [0, 0, 1]},
                             "projected_from": {"kind": "edge", "point": [0.5, 0.0, 0.25], "body": "b", "token": "t"}})
    steps, _, _ = sketch_build(0, sketch, PMAP)
    assert steps[0]["params"]["plane"] == {"origin": [0, 0, 0], "x_dir": [1, 0, 0], "y_dir": [0, -1, 0]}
    first = steps[1]["params"]["points"]
    assert first == [[10.0, 10.0], [20.0, 10.0]]
    turned = turned_over(sketch)
    arc = turned["curves"][-1]["geometry"]
    assert arc["center"] == [3, -1, 0] and arc["normal"] == [0, 0, -1]
    assert turned["curves"][-1]["projected_from"]["point"] == [0.5, 0.0, 0.25]
    assert turned["points"][0]["geometry"] == [1.0, 1.25, 0.0]
    assert sketch["curves"][-1]["geometry"]["center"] == [3, 1, 0]


def test_a_sketch_without_text_keeps_its_frame():
    sketch = text_box_sketch()
    sketch["curves"] = [c for c in sketch["curves"] if c["id"] != "c4"]
    steps, _, _ = sketch_build(0, sketch, PMAP)
    assert steps[0]["params"]["plane"]["y_dir"] == [0, 1, 0]


def test_a_sketch_whose_text_is_not_drawn_keeps_its_frame():
    sketch = text_box_sketch()
    sketch["curves"] = [c for c in sketch["curves"] if c["id"] in ("c4",)]
    steps, losses, _ = sketch_build(0, sketch, PMAP)
    assert steps[0]["params"]["plane"]["y_dir"] == [0, 1, 0] and len(losses) == 1
