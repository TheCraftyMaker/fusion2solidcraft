import re

import pytest

from scbundles import model_param, user_param
from fusion2solidcraft.params import ParamMap, write_parameters
from fusion2solidcraft.launch import open_session

FACTORS = {"mm": 1.0, "cm": 10.0, "in": 25.4}


# value is in Fusion API units: cm for lengths, rad for angles.
USER = [
    user_param("detail_depth", "0.3 cm", 0.3, "cm"),
    user_param("body_wall_thickness", "1 cm", 1.0, "cm"),
]
MODEL = [
    model_param("d1", "-detail_depth", -0.3, "cm", (3, "AlongDistance")),
    model_param("d2", "body_wall_thickness * 2", 2.0, "cm", (4, "Distance")),
    model_param("d3", "10 mm + 0.5 in", 2.27, "cm", (5, "Distance")),
    model_param("d4", "2.5", 2.5, "cm", (6, "Distance")),
    model_param("d5", "4", 4.0, "", (7, "Quantity")),
    model_param("d6", "30 deg", 0.5235987755982988, "deg", (8, "Angle")),
    model_param("d7", "d2 + d1", 1.7, "cm", (9, "Distance")),
]
VALUES_SC = {"detail_depth": 3.0, "body_wall_thickness": 10.0}


def evaluate(text, names):
    """Evaluate a converted expression to mm (or degrees, or a count) the way SolidCraft reads it."""

    def unit(m):
        number, word = m.group(1), m.group(2)
        return f"({number}*{FACTORS[word]})" if word in FACTORS else f"({number})"

    text = re.sub(r"\)\s*(mm|cm|in|deg)\b", lambda m: f")*{FACTORS.get(m.group(1), 1.0)}", text)
    return eval(re.sub(r"(\d+\.?\d*)\s*(mm|cm|in|deg)\b", unit, text), {}, dict(names))


class FakeBundle:
    def __init__(self, parameters):
        self._parameters = parameters

    def parameters(self):
        return self._parameters


class RecordingSession:
    def __init__(self):
        self.calls = []

    def batch(self, steps):
        self.calls.append(steps)
        return []


@pytest.mark.parametrize(
    "owner, role, expected",
    [
        (3, "AlongDistance", -3.0),
        (4, "Distance", 20.0),
        (5, "Distance", 22.7),
        (6, "Distance", 25.0),
        (7, "Quantity", 4.0),
        (8, "Angle", 30.0),
        (9, "Distance", 17.0),
    ],
)
def test_expression_conversion_table(owner, role, expected):
    pmap = ParamMap(USER + MODEL)
    text = pmap.expr_for(owner, role)
    assert evaluate(text, VALUES_SC) == pytest.approx(expected)


def test_expression_conversion_keeps_parameter_names():
    pmap = ParamMap(USER + MODEL)
    assert pmap.expr_for(3, "AlongDistance") == "-detail_depth"
    assert pmap.expr_for(4, "Distance") == "body_wall_thickness * 2"
    assert pmap.expr_for(99, "Distance") is None


def test_unusable_user_parameter_names_are_renamed_consistently():
    params = [
        user_param("my-wall", "2 mm", 0.2, "mm"),
        user_param("my_wall", "1 mm", 0.1, "mm"),
        user_param("2nd", "1 mm", 0.1, "mm"),
    ]
    pmap = ParamMap(params)
    assert pmap.sc_name("my-wall") == "my_wall_2"
    assert pmap.sc_name("my_wall") == "my_wall"
    assert pmap.sc_name("2nd") == "_2nd"
    assert pmap.sc_name("unknown") == "unknown"


def test_user_parameters_first():
    # The bundle lists the dependent parameter before the one that it uses.
    user = [
        user_param("b", "a * 2", 0.4, "mm"),
        user_param("a", "2 mm", 0.2, "mm"),
    ]
    session = RecordingSession()
    write_parameters(FakeBundle(MODEL[:1] + user + USER), session)
    (steps,) = session.calls
    names = [s["params"]["name"] for s in steps]
    assert names.index("a") < names.index("b")
    assert all(s["command"] == "parameters.add" for s in steps)
    assert "d1" not in names
    assert steps[names.index("b")]["params"] == {"name": "b", "expression": "a * 2", "unit": "mm"}


def test_write_parameters_passes_unit_for_bare_numbers():
    session = RecordingSession()
    write_parameters(FakeBundle([user_param("n", "4", 4.0, ""), user_param("l", "2.5", 2.5, "cm")]), session)
    (steps,) = session.calls
    assert steps[0]["params"] == {"name": "n", "expression": "4", "unit": ""}
    assert steps[1]["params"] == {"name": "l", "expression": "2.5", "unit": "cm"}


@pytest.mark.solidcraft
def test_live_expression_table(solidcraft_cli):
    session = open_session(cli=solidcraft_cli)
    try:
        write_parameters(FakeBundle(USER), session)
        pmap = ParamMap(USER + MODEL)
        steps = [
            {"command": "parameters.add", "params": {"name": f"t{i}", "expression": pmap.expr_for(o, r)}}
            for i, (o, r) in enumerate([(3, "AlongDistance"), (4, "Distance"), (5, "Distance"), (6, "Distance"), (9, "Distance")])
        ]
        steps.append({"command": "parameters.add", "params": {"name": "t_count", "expression": pmap.expr_for(7, "Quantity")}})
        steps.append({"command": "parameters.add", "params": {"name": "t_angle", "expression": pmap.expr_for(8, "Angle")}})
        results = session.batch(steps)
    finally:
        session.close()
    values = [r["value"] for r in results]
    assert values == pytest.approx([-3.0, 20.0, 22.7, 25.0, 17.0, 4.0, 30.0])


def test_unicode_parameter_names_are_kept_and_referenced():
    params = [
        user_param("\u00e9paisseur", "2 mm", 0.2, "mm"),
        user_param("paisseur", "1 mm", 0.1, "mm"),
        model_param("d1", "\u00e9paisseur * 2 + paisseur", 0.5, "mm", (1, "Distance")),
    ]
    pmap = ParamMap(params)
    assert pmap.sc_name("\u00e9paisseur") == "\u00e9paisseur"
    assert pmap.expr_for(1, "Distance") == "\u00e9paisseur * 2 + paisseur"


def test_numeric_expression_without_names_takes_the_unit():
    pmap = ParamMap([model_param("d1", "5+5", 1.0, "cm", (1, "Distance")),
                     model_param("d2", "1/2", 0.5, "deg", (2, "Angle"))])
    assert pmap.expr_for(1, "Distance") == "(5+5) cm"
    assert pmap.expr_for(2, "Angle") == "(1/2) deg"
    assert evaluate(pmap.expr_for(1, "Distance"), {}) == 100.0
