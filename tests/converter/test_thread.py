"""Thread to solid.thread: the steps, the options that fall back, and the check of what SolidCraft made."""
import pytest

from fusion2solidcraft.context import NotMapped
from thread_support import (cone_face, context, expr, face, feature, limited, mapped, steps_of, thread_record)


def one(make_bundle, record):
    params = mapped(context(make_bundle, record))
    assert len(params) == 1
    return params[0]


def refused(make_bundle, record, words):
    ctx = context(make_bundle, record)
    with pytest.raises(NotMapped) as caught:
        mapped(ctx)
    assert words in caught.value.reason
    return ctx


def test_a_full_length_cosmetic_thread(make_bundle):
    params = one(make_bundle, feature())
    assert params["faces"] == [{"body": "Body1", "point": [3.0, 0.0, 10.0]}]
    assert (params["name"], params["designation"], params["class"]) == ("Thread1", "M6x1", "6g")
    assert not {"hand", "modeled", "length", "offset", "from"} & set(params)


def test_the_faces_of_a_full_length_thread_share_one_step(make_bundle):
    params = one(make_bundle, feature(faces=[face(), face(2.0)]))
    assert [f["point"][0] for f in params["faces"]] == [3.0, 23.0]


@pytest.mark.parametrize("location, start", [("LowEnd", [0.0, 0.0, 0.0]), ("HighEnd", [0.0, 0.0, 20.0])])
def test_a_length_starts_from_the_end_that_fusion_measures_from(make_bundle, location, start):
    params = one(make_bundle, feature(thread=limited(8, offset=2), location=location))
    assert (params["from"], params["length"], params["offset"]) == (start, "8 mm", "2 mm")


def test_a_zero_offset_is_left_out(make_bundle):
    assert "offset" not in one(make_bundle, feature(thread=limited(8), location="LowEnd"))


def test_a_length_past_the_face_ends_with_the_face(make_bundle):
    assert one(make_bundle, feature(thread=limited(50), location="HighEnd"))["length"] == "50 mm"


def test_each_face_with_a_length_has_its_own_step_and_start(make_bundle):
    record = feature(thread=limited(8), faces=[face(), face(2.0)], location="HighEnd")
    params = mapped(context(make_bundle, record))
    assert [p["name"] for p in params] == ["Thread1", "Thread1 (2)"]
    assert [p["from"] for p in params] == [[0.0, 0.0, 20.0], [20.0, 0.0, 20.0]]


def test_a_left_hand_modeled_thread_is_left_to_the_shape_check(make_bundle):
    ctx = context(make_bundle, feature(thread=thread_record(is_right_handed=False, is_modeled=True, **{"class": ""})))
    params = mapped(ctx)[0]
    assert (params["hand"], params["modeled"]) == ("left", True) and "class" not in params
    assert any("modeled thread" in note for note in ctx.warnings)
    assert not ctx.session.calls("batch")


def test_a_bsp_thread_is_named_without_its_thread_count(make_bundle):
    ctx = context(make_bundle, feature(thread=thread_record(designation="G 1/2-14", pitch_cm=0.1)))
    assert mapped(ctx)[0]["designation"] == "G 1/2"


@pytest.mark.parametrize("over, words", [
    ({"designation": None}, "thread"),
    ({"is_modeled": None}, "settings"),
    ({"is_full_length": None}, "settings"),
])
def test_a_thread_without_its_data_falls_back(make_bundle, over, words):
    refused(make_bundle, feature(thread=thread_record(**over)), words)


def test_a_record_without_thread_data_falls_back(make_bundle):
    record = feature()
    record["properties"]["thread"] = None
    refused(make_bundle, record, "thread")


def test_a_length_without_its_end_falls_back(make_bundle):
    refused(make_bundle, feature(thread=limited(8)), "end")


def test_a_thread_without_faces_falls_back(make_bundle):
    refused(make_bundle, feature(faces=[], picks=[]), "face")


def test_faces_that_do_not_match_the_picks_fall_back(make_bundle):
    refused(make_bundle, feature(faces=[face(), face(2.0)], picks=[]), "face")


def test_an_incomplete_record_falls_back(make_bundle):
    refused(make_bundle, feature(read_errors=["threadInfo: RuntimeError"]), "could not read")


def test_a_length_that_names_a_parameter_follows_it(make_bundle):
    record = feature(thread=limited(8), location="LowEnd")
    record["properties"]["thread"]["length"] = expr("len", 0.8)
    assert one(make_bundle, record)["length"] == "len"


def test_the_face_takes_the_major_diameter_of_an_external_thread(make_bundle):
    offset, made = steps_of(context(make_bundle, feature(thread=thread_record(major_diameter_cm=0.5884))))
    assert offset["command"] == "solid.offset_face"
    assert offset["params"] == {"name": "Thread1 diameter", "body": "Body1", "faces": [[3.0, 0.0, 10.0]],
                                "distance": "-0.058 mm"}
    assert made["params"]["faces"] == [{"body": "Body1", "point": [2.942, 0.0, 10.0]}]


def test_a_bore_takes_the_minor_diameter_of_an_internal_thread(make_bundle):
    ctx = context(make_bundle, feature(thread=thread_record(is_internal=True, minor_diameter_cm=0.6035)))
    ctx.session.effects["solid.thread"].change = {"internal": True}
    offset, made = steps_of(ctx)
    assert offset["params"]["distance"] == "-0.0175 mm"
    assert made["params"]["faces"][0]["point"] == [3.0175, 0.0, 10.0]


def test_each_face_that_changes_has_its_own_offset_before_the_thread(make_bundle):
    record = feature(thread=thread_record(major_diameter_cm=0.5884), faces=[face(), face(2.0)])
    steps = steps_of(context(make_bundle, record))
    assert [s["command"] for s in steps] == ["solid.offset_face", "solid.offset_face", "solid.thread"]
    assert [s["params"]["name"] for s in steps[:2]] == ["Thread1 diameter", "Thread1 diameter (2)"]


def test_a_modeled_thread_sizes_the_face_itself(make_bundle):
    record = feature(thread=thread_record(is_modeled=True, major_diameter_cm=0.5884))
    assert [s["command"] for s in steps_of(context(make_bundle, record))] == ["solid.thread"]


def test_a_thread_without_the_diameter_of_its_face_falls_back(make_bundle):
    refused(make_bundle, feature(thread=thread_record(major_diameter_cm=None)), "diameter")


def internal(make_bundle, apex_z, half_angle=59.0):
    """A context of an internal thread whose bore has a cone face with its apex at height apex_z (mm)."""
    ctx = context(make_bundle, feature(thread=thread_record(is_internal=True, minor_diameter_cm=0.6035)))
    ctx.session.topo["Body1"]["faces"].append(cone_face(apex_z, half_angle))
    ctx.session.effects["solid.thread"].change = {"internal": True}
    return ctx


# The bore has a radius of 3 mm and runs from z = 0 to 20, so a 118 degree point has its apex 1.803 mm past its end.
TIP = 3 / 1.6642794823505174


@pytest.mark.parametrize("apex, mouth, direction", [(20 + TIP, [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]),
                                                    (-TIP, [0.0, 0.0, 20.0], [0.0, 0.0, -1.0])])
def test_a_bore_with_a_drill_point_is_drilled_again(make_bundle, apex, mouth, direction):
    hole, made = steps_of(internal(make_bundle, apex))
    assert hole["command"] == "solid.hole"
    assert hole["params"] == {"name": "Thread1 diameter", "position": mouth, "direction": direction,
                              "diameter": "6.035 mm", "depth": "20 mm", "tip_angle": "118 deg", "targets": ["Body1"]}
    assert made["params"]["faces"][0]["point"] == [3.0175, 0.0, 10.0]


def test_a_countersink_at_the_mouth_is_not_a_drill_point(make_bundle):
    # A 90 degree countersink at z = 0 has its apex 3 mm inside the bore.
    offset, _ = steps_of(internal(make_bundle, 3.0, 45.0))
    assert offset["command"] == "solid.offset_face"
