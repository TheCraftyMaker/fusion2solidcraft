import math

import pytest

from fusion2solidcraft.context import NotMapped
from scbundles import model_param, user_param
from pattern_support import angle, axis_pick, body_pick, circular, context, instances, mapped, number, one_step

COMMAND = "solid.pattern.circular"
FULL = {"name": "Pattern1", "bodies": ["Body1"], "axis": "Z", "count": "3"}
REVERSED = {"origin": [0, 0, 0], "dir": [0, 0, -1]}


def run(make_bundle, feature, **fields):
    return one_step(context(make_bundle, feature, **fields), "CircularPattern", COMMAND)


def refused(make_bundle, feature, **fields):
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), "CircularPattern")
    return str(err.value)


@pytest.mark.parametrize("degrees", [360, -360])
def test_full_turn_has_no_angle(make_bundle, degrees):
    assert run(make_bundle, circular(total_angle=angle(degrees))) == FULL


@pytest.mark.parametrize("name", ["Z", "Z Axis", "z axis"])
def test_origin_axis_is_a_letter(make_bundle, name):
    assert run(make_bundle, circular(picks=[body_pick(), axis_pick(name)]))["axis"] == "Z"


def test_x_axis_letter(make_bundle):
    feature = circular(picks=[body_pick(), axis_pick("X Axis")], axis_line={"origin_cm": [0, 0, 0], "direction": [1, 0, 0]})
    assert run(make_bundle, feature)["axis"] == "X"


def test_other_axis_gives_origin_and_direction(make_bundle):
    feature = circular(picks=[body_pick(), axis_pick("Axis1")], axis_line={"origin_cm": [1, 2, 0], "direction": [0, 0, 1]})
    assert run(make_bundle, feature)["axis"] == {"origin": [10, 20, 0], "dir": [0, 0, 1]}


def test_axis_that_is_a_circular_edge_has_no_name_and_gives_origin_and_direction(make_bundle):
    feature = circular(2, picks=[body_pick(), {"kind": "edge", "role": "axis", "body_token": "t1"}])
    assert run(make_bundle, feature)["axis"] == {"origin": [0, 0, 0], "dir": [0, 0, 1]}


def test_a_named_axis_that_points_elsewhere_is_not_a_letter(make_bundle):
    feature = circular(picks=[body_pick(), axis_pick("Z Axis")], axis_line={"origin_cm": [1, 0, 0], "direction": [0, 0, 1]})
    assert run(make_bundle, feature)["axis"] == {"origin": [10, 0, 0], "dir": [0, 0, 1]}


@pytest.mark.parametrize("degrees", [90, 270])
def test_partial_arc_gives_its_angle(make_bundle, degrees):
    assert run(make_bundle, circular(total_angle=angle(degrees))) == dict(FULL, angle=f"{degrees} deg")


def test_negative_angle_turns_the_axis(make_bundle):
    assert run(make_bundle, circular(total_angle=angle(-60))) == dict(FULL, axis=REVERSED, angle="-(-60 deg)")


def test_symmetric_arc_is_centred(make_bundle):
    feature = circular(total_angle=angle(90), symmetric=True)
    assert run(make_bundle, feature) == dict(FULL, angle="90 deg", alignment="center")


def test_symmetric_full_turn_is_a_full_turn(make_bundle):
    assert run(make_bundle, circular(4, symmetric=True)) == dict(FULL, count="4")


def test_symmetric_arc_of_an_even_count_does_not_map(make_bundle):
    assert "even" in refused(make_bundle, circular(4, total_angle=angle(90), symmetric=True))


def test_the_transforms_of_the_elements_do_not_count(make_bundle):
    """Fusion gives a circular element the turn of the next instance: 100 and 150 degrees here, for copies at 50 and 100."""
    elements = instances(3)
    for item, degrees in zip(elements[1:], (100, 150)):
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        item["transform"] = [c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    assert run(make_bundle, circular(total_angle=angle(100), elements=elements)) == dict(FULL, angle="100 deg")


def test_angle_follows_its_model_parameter(make_bundle):
    params = [user_param("a", "90 deg", math.pi / 2, "deg"), model_param("Angle1", "a", math.pi / 2, "deg", (1, "TotalAngle"))]
    feature = circular(total_angle={"expression": "a", "value": math.pi / 2, "name": "Angle1"})
    assert run(make_bundle, feature, params=params)["angle"] == "a"


def test_angle_without_a_role_is_written_in_degrees_from_radians(make_bundle):
    feature = circular(total_angle={"expression": "a", "value": math.pi / 2, "name": "None"})
    assert run(make_bundle, feature)["angle"] == "90 deg"


def test_count_follows_its_model_parameter(make_bundle):
    params = [user_param("n", "4", 4.0, ""), model_param("Quantity1", "n", 4.0, "", (1, "Quantity"))]
    feature = circular(4, quantity={"expression": "n", "value": 4.0, "name": "Quantity1"})
    assert run(make_bundle, feature, params=params)["count"] == "n"


@pytest.mark.parametrize("degrees", [360, 90])
def test_suppressed_instances_are_skipped_by_their_id(make_bundle, degrees):
    elements = list(reversed(instances(4, suppressed=[2, 3])))
    assert run(make_bundle, circular(4, elements=elements, total_angle=angle(degrees)))["skip"] == [3, 4]


def test_a_suppressed_original_does_not_map(make_bundle):
    assert "original" in refused(make_bundle, circular(elements=instances(3, suppressed=[0])))


@pytest.mark.parametrize("degrees", [360, 90])
def test_skip_with_a_symmetric_pattern_does_not_map(make_bundle, degrees):
    feature = circular(elements=instances(3, suppressed=[2]), total_angle=angle(degrees), symmetric=True)
    assert "centre" in refused(make_bundle, feature)


def test_suppressed_elements_without_the_ids_of_the_instances_do_not_map(make_bundle):
    elements = instances(3, suppressed=[1])
    elements[2]["id"] = 7
    assert "ids" in refused(make_bundle, circular(elements=elements))


def test_no_axis_line_does_not_map(make_bundle):
    feature = circular()
    feature["properties"]["axis_line"] = None
    assert "axis" in refused(make_bundle, feature)


@pytest.mark.parametrize("missing", ["total_angle", "quantity", "elements"])
def test_a_missing_record_does_not_map(make_bundle, missing):
    word = {"total_angle": "angle"}.get(missing, missing)
    assert word in refused(make_bundle, circular(**{missing: None}))


@pytest.mark.parametrize("degrees", [0, 400])
def test_an_angle_that_is_no_part_of_a_turn_does_not_map(make_bundle, degrees):
    assert "angle" in refused(make_bundle, circular(total_angle=angle(degrees)))


def test_a_count_that_differs_from_the_elements_does_not_map(make_bundle):
    assert "quantity 5 but 3 elements" in refused(make_bundle, circular(quantity=number(5)))


def test_a_single_instance_does_not_map(make_bundle):
    assert "one instance" in refused(make_bundle, circular(1))


def test_new_bodies_are_named_as_in_fusion(make_bundle):
    from scshapes import Box, box_cm

    result = [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1)), box_cm("t3", "Body3", Box(0, 0, 0, 2, 1, 1))]
    assert run(make_bundle, circular(), result=result)["body_names"] == ["Body2", "Body3"]
