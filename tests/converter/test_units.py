from fusion2solidcraft.units import cm_to_mm, expression, point_mm, rad_to_deg


def test_cm_to_mm():
    assert cm_to_mm(2.5) == 25.0
    assert cm_to_mm(0.3) == 3.0
    assert cm_to_mm(-0.05) == -0.5


def test_point_mm():
    assert point_mm([0.1, 0.25, 0.0]) == [1.0, 2.5, 0.0]


def test_rad_to_deg():
    assert rad_to_deg(3.141592653589793) == 180.0
    assert rad_to_deg(0.5235987755982988) == 30.0


def test_expression_bare_number_takes_the_unit():
    assert expression("2.5", "cm") == "2.5 cm"
    assert expression("4", "") == "4"
    assert expression("4", "ul") == "4"
    assert expression("-detail_depth", "mm") == "-detail_depth"
    assert expression("10 mm + 0.5 in", "mm") == "10 mm + 0.5 in"


def test_expression_renames_parameters_but_not_units():
    names = {"wall": "wall_2", "in": "never"}
    assert expression("wall * 2 + 1e3", "mm", names) == "wall_2 * 2 + 1e3"
    assert expression("0.5in", "mm", names) == "0.5in"


def test_expression_numeric_formula_takes_the_unit():
    assert expression("5+5", "cm") == "(5+5) cm"
    assert expression("1/2", "") == "1/2"
    assert expression("2 * wall", "cm") == "2 * wall"
