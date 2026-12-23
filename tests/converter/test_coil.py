"""Coil to solid.coil, from the two end caps and the round face of the Fusion feature."""
import pytest

from fusion2solidcraft.context import NotMapped
from mapper_support import steps_of
from primitive_support import context, face
from scbundles import model_param
from scshapes import Box, box_cm

NEW = [box_cm("t9", "Body1", Box(0, 0, 0, 1, 1, 1))]


def cap(centre, normal):
    """An end cap of a circular section of 4 mm."""
    return face("Plane", centre, normal, circles=[(centre, 0.2)])


def coil(radius=1.0, turn=1):
    """2.25 turns of 18 mm up from +X. `turn` is 1 for counterclockwise and -1 for clockwise."""
    out = radius + 0.2
    wire = face("NurbsSurface", (out, 0, 0), (1, 0, 0), box=(-out, -out, -0.2, out, out, 2.0))
    return [wire, cap((radius, 0, 0), (0, -turn, 0)), cap((0, turn * radius, 1.8), (-1, 0, 0))]


def params(**values):
    values = {"Diameter": 2.0, "SectionSize": 0.4, "TaperAngle": 0.0, "Revolutions": 2.25, "Height": 1.8, **values}
    units = {"Revolutions": "", "TaperAngle": "deg"}
    return [model_param(f"d{i}", expression(role, value), value, units.get(role, "mm"), (1, role))
            for i, (role, value) in enumerate(values.items()) if value is not None]


def expression(role, value):
    if role == "Revolutions":
        return f"{value:g}"
    return f"{value:g} deg" if role == "TaperAngle" else f"{value * 10:g} mm"


def mapped(make_bundle, faces, **values):
    ctx = context(make_bundle, "Coil", faces, NEW, params=params(**values))
    [step] = steps_of(ctx, "Coil", ["solid.coil"])
    return step


def test_a_coil_of_revolutions_and_height(make_bundle):
    assert mapped(make_bundle, coil()) == {
        "name": "Coil1", "base": [0.0, 0.0, 0.0], "diameter": "20 mm", "section_size": "4 mm", "section": "circular",
        "section_position": "center", "revolutions": "2.25", "height": "18 mm", "start_angle": "0 deg",
        "clockwise": False, "operation": "new", "body_name": "Body1"}


def test_a_clockwise_coil(make_bundle):
    assert mapped(make_bundle, coil(turn=-1))["clockwise"] is True


@pytest.mark.parametrize("radius, position", [(0.8, "inside"), (1.2, "outside")])
def test_the_section_position_follows_from_the_radius(make_bundle, radius, position):
    assert mapped(make_bundle, coil(radius))["section_position"] == position


def test_height_and_pitch(make_bundle):
    p = mapped(make_bundle, coil(), Revolutions=None, Pitch=0.8)
    assert (p["height"], p["pitch"]) == ("18 mm", "8 mm") and "revolutions" not in p


def square():
    faces = coil()
    faces[1]["circles"] = []
    return faces


@pytest.mark.parametrize("faces, values, word", [
    (coil(), {"TaperAngle": 0.1}, "taper"),
    (square(), {}, "circular"),
    (coil(), {"Height": 3.0}, "height"),
    (coil(), {"Diameter": 5.0}, "diameter"),
    (coil(), {"Revolutions": 2.5}, "turn"),
    (coil(), {"Revolutions": 0.5}, "turn"),
])
def test_a_coil_that_does_not_fit_falls_back(make_bundle, faces, values, word):
    with pytest.raises(NotMapped) as err:
        mapped(make_bundle, faces, **values)
    assert word in err.value.reason


def test_a_coil_that_changes_an_earlier_body_falls_back(make_bundle):
    ctx = context(make_bundle, "Coil", coil(), NEW, params=params())
    ctx.bodies.bind("t9", "Plate")
    with pytest.raises(NotMapped):
        steps_of(ctx, "Coil", [])
