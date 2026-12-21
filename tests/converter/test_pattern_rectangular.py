import pytest

from fusion2solidcraft.context import NotMapped
from scbundles import model_param, user_param
from pattern_support import along, context, element, grid, length, mapped, number, one_step, rectangular

COMMAND = "solid.pattern.rectangular"
BASE = {"name": "Pattern1", "bodies": ["Body1"], "dir1": [1, 0, 0], "count1": "3"}


def run(make_bundle, feature, **fields):
    return one_step(context(make_bundle, feature, **fields), "RectangularPattern", COMMAND)


def refused(make_bundle, feature, **fields):
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), "RectangularPattern")
    return str(err.value)


def test_spacing_gives_count_and_spacing(make_bundle):
    assert run(make_bundle, rectangular(along([0, 10, 20]))) == dict(BASE, spacing1="10 mm")


def test_extent_gives_count_extent_and_extent(make_bundle):
    feature = rectangular(along([0, 10, 20]), distance_type="Extent", distance_one=length(20))
    assert run(make_bundle, feature) == dict(BASE, distance1="count_extent", extent1="20 mm")


def test_copies_on_the_negative_side_flip_the_direction(make_bundle):
    assert run(make_bundle, rectangular(along([0, -10, -20]))) == dict(BASE, dir1=[-1, 0, 0], spacing1="10 mm")


def test_direction_is_sent_as_a_unit_vector(make_bundle):
    feature = rectangular(along([0, 10, 20], (0, 0.6, 0.8)), direction_one=[0, 0.6, 0.8])
    assert run(make_bundle, feature)["dir1"] == [0, 0.6, 0.8]


def test_two_directions_give_both_rows(make_bundle):
    feature = rectangular(grid([0, 10], [0, 5, 10]), direction_two=[0, 1, 0], quantity_one=number(2),
                          quantity_two=number(3), distance_two=length(5))
    assert run(make_bundle, feature) == {"name": "Pattern1", "bodies": ["Body1"], "dir1": [1, 0, 0], "count1": "2",
                                         "spacing1": "10 mm", "dir2": [0, 1, 0], "count2": "3", "spacing2": "5 mm"}


def test_second_direction_alone_is_sent_as_the_first(make_bundle):
    feature = rectangular(along([0, 5, 10], (0, 1, 0)), direction_two=[0, 1, 0], quantity_one=number(1),
                          quantity_two=number(3), distance_two=length(5))
    params = run(make_bundle, feature)
    assert (params["dir1"], params["count1"], params["spacing1"]) == ([0, 1, 0], "3", "5 mm")
    assert "dir2" not in params and "count2" not in params


def test_directions_that_are_not_square_are_solved_together(make_bundle):
    d2 = [0.6, 0.8, 0]
    steps = [element(0, 0), element(10, 0), element(6, 8), element(16, 8)]
    feature = rectangular(steps, direction_two=d2, quantity_one=number(2), quantity_two=number(2), distance_two=length(10))
    params = run(make_bundle, feature)
    assert (params["count1"], params["spacing1"], params["dir2"], params["spacing2"]) == ("2", "10 mm", d2, "10 mm")


def test_symmetric_odd_count_is_centred(make_bundle):
    feature = rectangular(along([-10, 0, 10]), symmetric_one=True)
    assert run(make_bundle, feature) == dict(BASE, spacing1="10 mm", alignment="center")


def test_symmetric_second_direction_gets_alignment2(make_bundle):
    feature = rectangular(grid([0, 10], [-5, 0, 5]), direction_two=[0, 1, 0], quantity_one=number(2),
                          quantity_two=number(3), distance_two=length(5), symmetric_two=True)
    params = run(make_bundle, feature)
    assert params["alignment2"] == "center" and "alignment" not in params


def test_symmetric_extent_of_the_half_distance_is_doubled(make_bundle):
    feature = rectangular(along([-10, 0, 10]), distance_type="Extent", distance_one=length(10), symmetric_one=True)
    params = run(make_bundle, feature)
    assert (params["distance1"], params["extent1"], params["alignment"]) == ("count_extent", "2 * (10 mm)", "center")


def test_symmetric_extent_of_the_whole_distance(make_bundle):
    feature = rectangular(along([-10, 0, 10]), distance_type="Extent", distance_one=length(20), symmetric_one=True)
    assert run(make_bundle, feature)["extent1"] == "20 mm"


def test_two_q_minus_one_instances_get_that_count_expression(make_bundle):
    params = [user_param("q", "2", 2.0, ""), model_param("Quantity1", "q", 2.0, "", (1, "QuantityOne"))]
    feature = rectangular(along([-10, 0, 10]), quantity_one={"expression": "q", "value": 2.0, "name": "Quantity1"},
                          symmetric_one=True)
    assert run(make_bundle, feature, params=params)["count1"] == "2 * (q) - 1"


def test_counts_and_lengths_follow_their_model_parameters(make_bundle):
    params = [user_param("n", "3", 3.0, ""), user_param("d", "10 mm", 1.0, "mm"),
              model_param("Quantity1", "n", 3.0, "", (1, "QuantityOne")),
              model_param("Distance1", "d", 1.0, "mm", (1, "DistanceOne"))]
    feature = rectangular(along([0, 10, 20]), quantity_one={"expression": "n", "value": 3.0, "name": "Quantity1"},
                          distance_one={"expression": "d", "value": 1.0, "name": "Distance1"})
    result = run(make_bundle, feature, params=params)
    assert (result["count1"], result["spacing1"]) == ("n", "d")


def test_suppressed_instances_are_skipped_by_their_number(make_bundle):
    feature = rectangular(grid([0, 10], [0, 5, 10], suppressed=[(10, 10), (0, 5)]), direction_two=[0, 1, 0],
                          quantity_one=number(2), quantity_two=number(3), distance_two=length(5))
    assert run(make_bundle, feature)["skip"] == [2, 6]


def test_suppressed_instance_in_one_row_is_skipped(make_bundle):
    assert run(make_bundle, rectangular(along([0, 10, 20], suppressed=[2])))["skip"] == [3]


def test_a_suppressed_original_does_not_map(make_bundle):
    assert "original" in refused(make_bundle, rectangular(along([0, 10, 20], suppressed=[0])))


def test_skip_with_centred_instances_does_not_map(make_bundle):
    feature = rectangular(along([-10, 0, 10], suppressed=[2]), symmetric_one=True)
    assert "centre" in refused(make_bundle, feature)


def test_spacing_that_differs_from_the_elements_names_both_position_sets(make_bundle):
    message = refused(make_bundle, rectangular(along([0, 10, 20]), distance_one=length(12)))
    assert "0, 10, 20" in message and "0, 12, 24" in message


def test_extent_that_differs_from_the_elements_does_not_map(make_bundle):
    message = refused(make_bundle, rectangular(along([0, 10, 20]), distance_type="Extent", distance_one=length(30)))
    assert "0, 10, 20" in message and "0, 15, 30" in message


def test_uneven_elements_do_not_map(make_bundle):
    assert "0, 10, 25" in refused(make_bundle, rectangular(along([0, 10, 25])))


def test_elements_off_the_directions_do_not_map(make_bundle):
    assert "direction" in refused(make_bundle, rectangular(along([0, 10, 20], (1, 1, 0))))


def test_a_grid_with_a_hole_does_not_map(make_bundle):
    feature = rectangular([element(0, 0), element(10, 0), element(0, 5)], direction_two=[0, 1, 0],
                          quantity_one=number(2), quantity_two=number(2), distance_two=length(5))
    assert "grid" in refused(make_bundle, feature)


def test_even_count_symmetric_does_not_map(make_bundle):
    assert "-5, 5" in refused(make_bundle, rectangular(along([-5, 5]), quantity_one=number(2), symmetric_one=True))


def test_a_single_instance_does_not_map(make_bundle):
    assert "one instance" in refused(make_bundle, rectangular(along([0]), quantity_one=number(1)))


@pytest.mark.parametrize("field", ["direction_one", "distance_one", "distance_type"])
def test_missing_record_data_does_not_map(make_bundle, field):
    refused(make_bundle, rectangular(along([0, 10, 20]), **{field: None}))


def test_missing_elements_do_not_map(make_bundle):
    feature = rectangular(along([0, 10, 20]))
    feature["properties"]["elements"] = None
    assert "elements" in refused(make_bundle, feature)


def test_count_without_a_quantity_record_is_the_number_of_instances(make_bundle):
    assert run(make_bundle, rectangular(along([0, 10, 20]), quantity_one=None))["count1"] == "3"


def test_unknown_distance_type_does_not_map(make_bundle):
    assert "distance type" in refused(make_bundle, rectangular(along([0, 10, 20]), distance_type=7))


def test_read_errors_do_not_map(make_bundle):
    assert "quantity_two" in refused(make_bundle, rectangular(along([0, 10, 20]), read_errors=["quantity_two"]))


def test_new_bodies_are_named_as_in_fusion(make_bundle):
    from scshapes import Box, box_cm

    bodies = [box_cm("t2", "Body2", Box(10, 0, 0, 20, 1, 1)), box_cm("t3", "Body3", Box(20, 0, 0, 30, 1, 1))]
    ctx = context(make_bundle, rectangular(along([0, 10, 20])), bodies)
    params = one_step(ctx, "RectangularPattern", COMMAND)
    assert params["body_names"] == ["Body2", "Body3"]
    assert ctx.bodies.sc_name("t3") == "Body3"


def test_no_names_when_the_new_bodies_are_not_the_copies(make_bundle):
    from scshapes import Box, box_cm

    ctx = context(make_bundle, rectangular(along([0, 10, 20])), [box_cm("t2", "Body2", Box(10, 0, 0, 20, 1, 1))])
    assert "body_names" not in one_step(ctx, "RectangularPattern", COMMAND)


def test_no_names_when_an_instance_is_skipped(make_bundle):
    from scshapes import Box, box_cm

    ctx = context(make_bundle, rectangular(along([0, 10, 20], suppressed=[2])),
                  [box_cm("t2", "Body2", Box(10, 0, 0, 20, 1, 1))])
    params = one_step(ctx, "RectangularPattern", COMMAND)
    assert "body_names" not in params and params["skip"] == [3]
