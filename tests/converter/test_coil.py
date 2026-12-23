"""Coil to solid.coil, from the two end caps and the round face of the Fusion feature."""
import math

import pytest

from fusion2solidcraft.context import NotMapped
from mapper_support import steps_of
from primitive_support import context, face
from scbundles import model_param
from scshapes import Box, box_cm

NEW = [box_cm("t9", "Body1", Box(0, 0, 0, 1, 1, 1))]


def cap(centre, normal):
    """An end cap of a circular section of 4 mm."""
    return face("Plane", centre, normal, box=tuple(centre) * 2, circles=[(centre, 0.2)])


def coil(radius=1.0, turn=1, angle=0, at=(0, 0, 0), rise=1.8):
    """2.25 turns up from `angle` degrees around the Z axis through `at` (cm). `turn` is 1 for counterclockwise and -1
    for clockwise."""
    out = radius + 0.2
    low = math.radians(angle)
    high = low + turn * 2.25 * 2 * math.pi

    def place(a, z):
        return (at[0] + radius * math.cos(a), at[1] + radius * math.sin(a), at[2] + z)

    wire = face("NurbsSurface", (at[0] + out, at[1], at[2]), (1, 0, 0),
                box=(at[0] - out, at[1] - out, at[2] - 0.2, at[0] + out, at[1] + out, at[2] + rise + 0.2))
    return [wire, cap(place(low, 0), (turn * math.sin(low), -turn * math.cos(low), 0)),
            cap(place(high, rise), (-turn * math.sin(high), turn * math.cos(high), 0))]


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


def test_the_start_angle_and_the_base_follow_from_the_faces(make_bundle):
    p = mapped(make_bundle, coil(angle=120, at=(3, -4, 5)))
    assert (p["base"], p["start_angle"], p["clockwise"]) == ([30.0, -40.0, 50.0], "120 deg", False)


def test_revolutions_and_pitch(make_bundle):
    p = mapped(make_bundle, coil(), Height=None, Pitch=0.8)
    assert (p["revolutions"], p["pitch"]) == ("2.25", "8 mm") and "height" not in p


def tilted():
    faces = coil()
    faces[1]["normal"] = [0, -0.6, 0.8]
    return faces


def lopsided(rise=1.8):
    """A coil whose box is not as wide in Y as in X, as the box of a spiral or of a part of a turn."""
    faces = coil(rise=rise)
    faces[0]["box_cm"][4] += 0.5
    return faces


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
    (tilted(), {}, "Z axis"),
    (lopsided(rise=0.0), {"Height": None, "Pitch": 0.8}, "spiral"),
    (lopsided(), {"Revolutions": 0.5, "Height": 1.8}, "less than one turn"),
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
