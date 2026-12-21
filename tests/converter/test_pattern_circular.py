import pytest

from fusion2solidcraft.context import NotMapped
from scbundles import model_param, user_param
from pattern_support import (angle, axis_pick, body_pick, circular, context, element, mapped, number, one_step, turn, turns)

COMMAND = "solid.pattern.circular"
FULL = {"name": "Pattern1", "bodies": ["Body1"], "axis": "Z", "count": "3"}


def run(make_bundle, feature, **fields):
    return one_step(context(make_bundle, feature, **fields), "CircularPattern", COMMAND)


def refused(make_bundle, feature, **fields):
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), "CircularPattern")
    return str(err.value)


def test_full_turn_has_no_angle(make_bundle):
    assert run(make_bundle, circular(turns([0, 120, 240]))) == FULL


def test_full_turn_in_the_other_direction_is_the_same_set(make_bundle):
    assert run(make_bundle, circular(turns([0, -120, -240]))) == FULL


@pytest.mark.parametrize("name", ["Z", "Z Axis", "z axis"])
def test_origin_axis_is_a_letter(make_bundle, name):
    feature = circular(turns([0, 120, 240]), picks=[body_pick(), axis_pick(name)])
    assert run(make_bundle, feature)["axis"] == "Z"


def test_x_axis_letter(make_bundle):
    feature = circular(turns([0, 120, 240], axis=(1, 0, 0)), picks=[body_pick(), axis_pick("X Axis")],
                       axis_line={"origin_cm": [0, 0, 0], "direction": [1, 0, 0]})
    assert run(make_bundle, feature)["axis"] == "X"


def test_other_axis_gives_origin_and_direction(make_bundle):
    feature = circular(turns([0, 120, 240], origin=(1, 2, 0)), picks=[body_pick(), axis_pick("Axis1")],
                       axis_line={"origin_cm": [1, 2, 0], "direction": [0, 0, 1]})
    assert run(make_bundle, feature)["axis"] == {"origin": [10, 20, 0], "dir": [0, 0, 1]}


def test_axis_that_is_a_circular_edge_has_no_name_and_gives_origin_and_direction(make_bundle):
    feature = circular(turns([0, 180]), picks=[body_pick(), {"kind": "edge", "role": "axis", "body_token": "t1"}],
                       quantity=number(2))
    assert run(make_bundle, feature)["axis"] == {"origin": [0, 0, 0], "dir": [0, 0, 1]}


def test_a_named_axis_that_points_elsewhere_is_not_a_letter(make_bundle):
    feature = circular(turns([0, 120, 240], origin=(1, 0, 0)), picks=[body_pick(), axis_pick("Z Axis")],
                       axis_line={"origin_cm": [1, 0, 0], "direction": [0, 0, 1]})
    assert run(make_bundle, feature)["axis"] == {"origin": [10, 0, 0], "dir": [0, 0, 1]}


def test_partial_arc_includes_both_ends(make_bundle):
    feature = circular(turns([0, 45, 90]), total_angle=angle(90))
    assert run(make_bundle, feature) == dict(FULL, angle="90 deg")


def test_partial_arc_the_other_way_turns_the_axis(make_bundle):
    feature = circular(turns([0, -45, -90]), total_angle=angle(90))
    assert run(make_bundle, feature) == dict(FULL, axis={"origin": [0, 0, 0], "dir": [0, 0, -1]}, angle="90 deg")


def test_partial_arc_past_half_a_turn(make_bundle):
    feature = circular(turns([0, 135, 270]), total_angle=angle(270))
    assert run(make_bundle, feature) == dict(FULL, angle="270 deg")


def test_partial_arc_past_half_a_turn_the_other_way(make_bundle):
    feature = circular(turns([0, -100, -200]), total_angle=angle(200))
    assert run(make_bundle, feature) == dict(FULL, axis={"origin": [0, 0, 0], "dir": [0, 0, -1]}, angle="200 deg")


def test_suppressed_instance_of_an_arc_past_half_a_turn(make_bundle):
    elements = [turn(0), turn(135), turn(270, suppressed=True)]
    assert run(make_bundle, circular(elements, total_angle=angle(270)))["skip"] == [3]


def test_symmetric_arc_is_centred(make_bundle):
    feature = circular(turns([-45, 0, 45]), total_angle=angle(90), symmetric=True)
    assert run(make_bundle, feature) == dict(FULL, angle="90 deg", alignment="center")


def test_symmetric_arc_with_the_half_angle_is_doubled(make_bundle):
    feature = circular(turns([-45, 0, 45]), total_angle=angle(45), symmetric=True)
    assert run(make_bundle, feature)["angle"] == "2 * (45 deg)"


def test_angle_follows_its_model_parameter(make_bundle):
    params = [user_param("a", "90 deg", 1.5707963267948966, "deg"),
              model_param("Angle1", "a", 1.5707963267948966, "deg", (1, "TotalAngle"))]
    feature = circular(turns([0, 45, 90]), total_angle={"expression": "a", "value": 1.5707963267948966, "name": "Angle1"})
    assert run(make_bundle, feature, params=params)["angle"] == "a"


def test_angle_without_a_role_is_written_in_degrees_from_radians(make_bundle):
    feature = circular(turns([0, 45, 90]), total_angle={"expression": "a", "value": 1.5707963267948966, "name": "None"})
    assert run(make_bundle, feature)["angle"] == "90 deg"


def test_count_follows_its_model_parameter(make_bundle):
    params = [user_param("n", "4", 4.0, ""), model_param("Quantity1", "n", 4.0, "", (1, "Quantity"))]
    feature = circular(turns([0, 90, 180, 270]), quantity={"expression": "n", "value": 4.0, "name": "Quantity1"})
    assert run(make_bundle, feature, params=params)["count"] == "n"


def test_suppressed_instances_are_skipped_by_their_number(make_bundle):
    elements = [turn(0), turn(90), turn(180, suppressed=True), turn(270, suppressed=True)]
    feature = circular(elements, quantity=number(4))
    assert run(make_bundle, feature)["skip"] == [3, 4]


def test_suppressed_instance_of_a_partial_arc(make_bundle):
    feature = circular([turn(0), turn(45, suppressed=True), turn(90)], total_angle=angle(90))
    assert run(make_bundle, feature)["skip"] == [2]


def test_a_suppressed_original_does_not_map(make_bundle):
    assert "original" in refused(make_bundle, circular([turn(0, suppressed=True), turn(120), turn(240)]))


def test_skip_with_a_centred_arc_does_not_map(make_bundle):
    feature = circular([turn(-45), turn(0, ), turn(45, suppressed=True)], total_angle=angle(90))
    assert "centre" in refused(make_bundle, feature)


def test_angle_that_differs_from_the_elements_names_both_sets(make_bundle):
    message = refused(make_bundle, circular(turns([0, 45, 90]), total_angle=angle(120)))
    assert "0, 45, 90" in message and "0, 60, 120" in message


def test_uneven_angles_do_not_map(make_bundle):
    assert "0, 30, 90" in refused(make_bundle, circular(turns([0, 30, 90]), total_angle=angle(90)))


def test_elements_that_turn_about_another_axis_do_not_map(make_bundle):
    feature = circular(turns([0, 120, 240], origin=(5, 0, 0)))
    assert "axis" in refused(make_bundle, feature)


def test_elements_that_move_do_not_map(make_bundle):
    assert "axis" in refused(make_bundle, circular([turn(0), element(10), turn(240)]))


def test_no_axis_line_does_not_map(make_bundle):
    feature = circular(turns([0, 120, 240]))
    feature["properties"]["axis_line"] = None
    assert "axis" in refused(make_bundle, feature)


def test_partial_arc_without_an_angle_record_does_not_map(make_bundle):
    refused(make_bundle, circular(turns([0, 45, 90]), total_angle=None))


def test_missing_elements_do_not_map(make_bundle):
    feature = circular(turns([0, 120, 240]))
    feature["properties"]["elements"] = None
    assert "elements" in refused(make_bundle, feature)


def test_count_without_a_quantity_record_is_the_number_of_instances(make_bundle):
    assert run(make_bundle, circular(turns([0, 120, 240]), quantity=None))["count"] == "3"


def test_a_single_instance_does_not_map(make_bundle):
    assert "one instance" in refused(make_bundle, circular([turn(0)]))


def test_new_bodies_are_named_as_in_fusion(make_bundle):
    from scshapes import Box, box_cm

    result = [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1)), box_cm("t3", "Body3", Box(0, 0, 0, 2, 1, 1))]
    params = run(make_bundle, circular(turns([0, 120, 240])), result=result)
    assert params["body_names"] == ["Body2", "Body3"]
