"""The place, direction and frame of a text whose record has its layout, and the extrude of such a text."""
import copy

import pytest

from convert_support import fake
from fusion2solidcraft.sketch_text import built_turned
from fusion2solidcraft.sketch_text_box import faces_back
from fusion2solidcraft.sketch_text_fit import fit_texts
from sketch_fixtures import built, fixture_sketch, messages, params_of
from sketch_records import curve
from extrude_support import text_box_sketch


def text(index, change=None):
    record, params = fixture_sketch("sketch_text", index)
    if change:
        change(record)
    made = built(record, params)
    return record, made, (params_of(made, "sketch.text") or [None])[0]


def test_a_text_in_a_turned_box():
    _, made, step = text(0)
    assert step["at"] == pytest.approx([20.0, 7.5]) and step["angle"] == pytest.approx(11.459156)
    assert step["bold"] is True and "italic" not in step
    assert not made.drawer.turned


def test_a_flipped_text_is_built_turned_over():
    record, made, step = text(2)
    assert made.drawer.turned and step["angle"] == pytest.approx(180.0) and step["at"] == [80.0, -7.5]
    assert not faces_back(record, record["curves"][-1])


def _clockwise(record):
    """The box of a text that faces the back of the sketch: its lines turn the other way."""
    for c in record["curves"][:4]:
        for end in ("start", "end"):
            c["geometry"][end][1] *= -1


def test_a_text_whose_box_turns_clockwise_faces_the_back():
    record, made, step = text(4, _clockwise)
    assert faces_back(record, record["curves"][-1]) and made.drawer.turned
    assert step["angle"] == pytest.approx(0.0) and step["at"] == [140.0, 7.5]


def test_a_flip_of_a_text_that_faces_the_back_reads_correctly():
    def change(record):
        _clockwise(record)
        record["curves"][-1]["geometry"]["flip"] = [False, True]
    assert not built_turned(text(4, change)[0])


@pytest.mark.parametrize("index, align", [(6, "baseline"), (8, "top"), (10, "baseline")])
def test_a_text_on_a_path_stands_on_it_or_hangs_below_it(index, align):
    _, made, step = text(index)
    assert step["path"] == "f_c0" and step["vertical_align"] == align and step["align"] == "center"
    assert messages(made) == []


def _geometry(record):
    return record["curves"][-1]["geometry"]


@pytest.mark.parametrize("change, why", [
    (lambda r: _geometry(r)["layout"].update(path="gone"), "path"),
    (lambda r: _geometry(r)["layout"].update(kind="fit_on_path"), "spread"),
    (lambda r: _geometry(r)["layout"].update(spacing=20), "space between"),
    (lambda r: _geometry(r).update(flip=[True, False]), "mirrored"),
])
def test_a_text_on_a_path_that_solidcraft_cannot_draw_is_a_loss(change, why):
    _, made, step = text(6, change)
    assert step is None and len(messages(made)) == 1 and why in messages(made)[0]


def test_an_underline_is_a_loss():
    _, made, step = text(0, lambda r: _geometry(r).update(style=6))
    assert step["italic"] is True and "bold" not in step and "underline" in messages(made)[0]


def test_two_texts_that_face_opposite_ways_draw_only_the_first():
    def add(record):
        second = copy.deepcopy(record["curves"][-1])
        second["id"], second["geometry"]["flip"] = "c9", [False, False]
        record["curves"].append(second)
    _, made, _ = text(2, add)
    assert len(params_of(made, "sketch.text")) == 1 and "c9" in messages(made)[0]


@pytest.mark.parametrize("content, align", [("A\nLONGER", "left"), ("LONGER", "center")])
def test_only_a_text_of_several_lines_keeps_its_alignment(content, align):
    _, _, step = text(4, lambda r: _geometry(r).update(text=content))
    assert step["align"] == align


def test_a_construction_line_beside_the_box_does_not_change_the_frame():
    record = text_box_sketch()
    before = built_turned(record)
    record["curves"].append(curve("d", "SketchLine", {"start": [0, 0, 0], "end": [1, 3, 0]}, construction=True))
    assert before and built_turned(record)


def box_reply(x0, y0, x1, y1):
    return {"curves": [{"link": "j1", "start_at": [x0, y0], "end_at": [x1, y1]}]}


def edits(session):
    return [s["params"] for c in session.calls("batch") for s in c[1] if s["command"] == "sketch.edit_text"]


STEP = {"command": "sketch.text", "params": {"text": "ABC", "at": [0.0, 0.0], "height": 6.0, "angle": 0.0, "font": "F"}}


def test_the_ink_sets_the_height_the_letter_spacing_and_the_place():
    session = fake()
    session.effects["sketch.text"] = lambda s, params: {"link": "j1"}
    session.inspected["text height probe"] = box_reply(0, 0, 4, 5.9)
    session.inspected["S"] = box_reply(0, 0, 10, 6)

    def edit(_, params):
        if "letter_spacing" in params:
            session.inspected["S"] = box_reply(0, 0, 12, 6)
        return {}

    session.effects["sketch.edit_text"] = edit
    assert fit_texts(session, "S", [STEP], [{"link": "j1"}], [[1, 0, 13, 6]]) is None
    height, spacing, place = edits(session)
    assert height["height"] == pytest.approx(6 * 6 / 5.9)
    assert spacing["letter_spacing"] == pytest.approx(1.0)  # 2 mm more, over two gaps
    assert place["at"] == pytest.approx([1.0, 0.0])


def test_lines_that_are_further_apart_than_in_fusion_are_reported():
    session = fake()
    session.inspected["S"] = box_reply(0, 0, 10, 16)
    step = {**STEP, "params": {**STEP["params"], "text": "A\nB"}}
    assert "1.000 mm" in fit_texts(session, "S", [step], [{"link": "j1"}], [[0, 0, 10, 15]])


def test_a_text_that_has_the_recorded_ink_is_not_edited():
    session = fake()
    session.inspected["S"] = box_reply(0, 0, 10, 6)
    assert fit_texts(session, "S", [STEP], [{"link": "j1"}], [[0, 0, 10, 6]]) is None
    assert edits(session) == []
    assert session._snapshots == {}
