"""Symmetric rectangular patterns, negative distances, and a quantity without a distance."""
from pattern_support import (ROW, along, body_pick, bodymap, context, feature_pick, grid, length, mapped, number, rectangular,
                             rectangular_params, rectangular_refusal)
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm


def test_symmetric_odd_count_is_centred(make_bundle):
    feature = rectangular(along([-10, 0, 10]), symmetric_one=True)
    assert rectangular_params(make_bundle, feature) == dict(ROW, spacing1="10 mm", alignment="center")


def test_symmetric_second_direction_gets_alignment2(make_bundle):
    feature = rectangular(grid([0, 10], [-5, 0, 5]), direction_two=[0, 1, 0], quantity_one=number(2),
                          quantity_two=number(3), distance_two=length(5), symmetric_two=True)
    params = rectangular_params(make_bundle, feature)
    assert params["alignment2"] == "center" and "alignment" not in params


def test_symmetric_extent_of_the_half_distance_is_doubled(make_bundle):
    feature = rectangular(along([-10, 0, 10]), distance_type="Extent", distance_one=length(10), symmetric_one=True)
    params = rectangular_params(make_bundle, feature)
    assert (params["distance1"], params["extent1"], params["alignment"]) == ("count_extent", "2 * (10 mm)", "center")


def test_negative_distance_turns_the_direction(make_bundle):
    feature = rectangular(along([0, -10, -20]), distance_one=length(-10))
    assert rectangular_params(make_bundle, feature) == dict(ROW, dir1=[-1, 0, 0], spacing1="-(-10 mm)")


def test_negative_extent_turns_the_direction(make_bundle):
    feature = rectangular(along([0, -10, -20]), distance_type="Extent", distance_one=length(-20))
    params = rectangular_params(make_bundle, feature)
    assert (params["dir1"], params["extent1"]) == ([-1, 0, 0], "-(-20 mm)")


STACKED = {"direction_two": [0, 1, 0], "quantity_two": number(2), "distance_two": length(0)}


def stacked(suppressed=()):
    """The elements of a pattern with quantity 2 and distance 0 along direction two."""
    return along([0, 10, 20, 0, 10, 20], suppressed=suppressed)


def stack_steps(make_bundle, feature, bodies=("t1",), **fields):
    """The params of the steps for a pattern that stacks bodies: the row, then a copy in place for each further layer."""
    session = FakeSession({"Body" + t[1:]: box_mm(Box(0, 0, 0, 1, 1, 1)) for t in bodies})
    steps = mapped(context(make_bundle, feature, session=session, bodies=bodymap(*bodies), **fields), "RectangularPattern")
    assert [s["command"] for s in steps] == ["solid.pattern.rectangular"] + ["solid.move"] * (len(steps) - 1)
    return [s["params"] for s in steps]


def results(first, last):
    """Fusion result bodies Body<first> to Body<last>."""
    return [box_cm(f"t{n}", f"Body{n}", Box(0, 0, 0, 1, 1, 1)) for n in range(first, last + 1)]


def test_second_direction_without_a_distance_copies_the_row_in_place(make_bundle):
    row, copy = stack_steps(make_bundle, rectangular(stacked(), **STACKED), result=results(1, 6))
    assert row == dict(ROW, spacing1="10 mm", body_names=["Body2", "Body3"])
    assert copy == {"name": "Pattern1 (2)", "bodies": ["Body1", "Body2", "Body3"], "copy": True,
                    "body_names": ["Body4", "Body5", "Body6"]}


def test_each_further_layer_is_one_copy(make_bundle):
    feature = rectangular(along([0, 10] * 3), quantity_one=number(2), **dict(STACKED, quantity_two=number(3)))
    steps = stack_steps(make_bundle, feature, result=results(1, 6))
    assert [s["body_names"] for s in steps] == [["Body2"], ["Body3", "Body4"], ["Body5", "Body6"]]
    assert [s["bodies"] for s in steps[1:]] == [["Body1", "Body2"]] * 2


def test_first_direction_without_a_distance_copies_the_row_in_place(make_bundle):
    feature = rectangular([e for e in grid([0], [0, 10, 20]) for _ in range(2)], quantity_one=number(2),
                          distance_one=length(0), direction_two=[0, 1, 0], quantity_two=number(3), distance_two=length(10))
    row, copy = stack_steps(make_bundle, feature, result=results(1, 6))
    assert (row["dir1"], row["count1"], row["spacing1"]) == ([0, 1, 0], "3", "10 mm")
    assert not {"dir2", "count2", "spacing2"} & set(row)
    assert copy["bodies"] == ["Body1", "Body2", "Body3"]


def test_an_expression_that_gives_zero_copies_the_row_in_place(make_bundle):
    zero = {"expression": "5 mm - 5 mm", "value": 0.0, "name": "Distance"}
    for kind, distance in (("Spacing", 10), ("Extent", 20)):
        feature = rectangular(stacked(), distance_type=kind, distance_one=length(distance), **dict(STACKED, distance_two=zero))
        row, _ = stack_steps(make_bundle, feature, result=results(1, 6))
        assert not {"dir2", "count2", "spacing2", "distance2", "extent2"} & set(row)


def test_every_input_body_is_copied_in_place(make_bundle):
    feature = rectangular(stacked(), picks=[body_pick("t1", "Body1"), body_pick("t2", "Body2")], **STACKED)
    row, copy = stack_steps(make_bundle, feature, bodies=("t1", "t2"), result=results(1, 12))
    assert row["body_names"] == ["Body3", "Body4", "Body5", "Body6"]
    assert copy["bodies"] == ["Body1", "Body2", "Body3", "Body4", "Body5", "Body6"]
    assert copy["body_names"] == ["Body7", "Body8", "Body9", "Body10", "Body11", "Body12"]


def test_suppressed_stack_gets_free_names(make_bundle):
    """A suppressed item has no result, and the copy in place must name the bodies of the row."""
    row, copy = stack_steps(make_bundle, rectangular(stacked(), **STACKED), suppressed=True)
    assert row["body_names"] == ["Body1 (1)", "Body1 (2)"]
    assert copy["bodies"] == ["Body1", "Body1 (1)", "Body1 (2)"]
    assert copy["body_names"] == ["Body1 (3)", "Body1 (4)", "Body1 (5)"]


def test_second_direction_without_a_distance_adds_nothing_to_features(make_bundle):
    feature = rectangular(stacked(), entity="Features", picks=[feature_pick()], **STACKED)
    params = rectangular_params(make_bundle, feature, built={0: [7]})
    assert params == {"name": "Pattern1", "features": ["7"], "dir1": [1, 0, 0], "count1": "3", "spacing1": "10 mm"}


def test_suppressed_element_in_a_stack_does_not_map(make_bundle):
    assert "same place" in rectangular_refusal(make_bundle, rectangular(stacked(suppressed=[4]), **STACKED))


def test_skip_with_centred_instances_does_not_map(make_bundle):
    feature = rectangular(along([-10, 0, 10], suppressed=[2]), symmetric_one=True)
    assert "centre" in rectangular_refusal(make_bundle, feature)


def test_even_count_symmetric_does_not_map(make_bundle):
    feature = rectangular(along([-10, 0, 10, 20]), quantity_one=number(4), symmetric_one=True)
    assert "-10, 0, 10, 20" in rectangular_refusal(make_bundle, feature)
