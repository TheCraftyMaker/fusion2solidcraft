"""Symmetric rectangular patterns, negative distances, and a quantity without a distance."""
from pattern_support import (ROW, along, feature_pick, grid, length, number, rectangular,
                             rectangular_params, rectangular_refusal)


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


def test_second_direction_without_a_distance_stacks_the_bodies(make_bundle):
    params = rectangular_params(make_bundle, rectangular(stacked(), **STACKED))
    assert params == dict(ROW, spacing1="10 mm", dir2=[0, 1, 0], count2="2", spacing2="0 mm")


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
