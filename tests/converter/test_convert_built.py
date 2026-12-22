"""The converter keeps the SolidCraft feature ids of each item that converted, for the patterns that copy them."""

import pytest

from fusion2solidcraft import convert as convert_module
from fusion2solidcraft.conversion_state import ConversionState
from fusion2solidcraft.feature_steps import feature_ids
from fusion2solidcraft.report import CONVERTED, FALLBACK
from convert_support import fake, plate_bundle, run

FEATURE_ID = 42


@pytest.fixture
def states(monkeypatch):
    """The ConversionState objects that the conversions of a test make."""
    made = []

    class Capturing(ConversionState):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            made.append(self)

    monkeypatch.setattr(convert_module, "ConversionState", Capturing)
    return made


def with_feature_id(session):
    plain = session.effects["solid.extrude"]
    session.effects["solid.extrude"] = lambda s, params: dict(plain(s, params), feature=FEATURE_ID)
    return session


def test_feature_ids_takes_feature_of_each_result_once():
    steps = [{"command": "solid.box"}, {"command": "solid.move"}, {"command": "solid.fillet"}]
    results = [{"feature": 3}, {"feature": 3}, {"feature": 5, "created_bodies": []}]
    assert feature_ids(steps, results) == [3, 5]


def test_feature_ids_takes_sketch_of_a_sketch_create_result():
    steps = [{"command": "sketch.create"}, {"command": "solid.extrude"}]
    assert feature_ids(steps, [{"sketch": 7}, {"feature": 8}]) == [7, 8]


def test_feature_ids_ignores_results_without_an_integer_id():
    steps = [{"command": "a"}, {"command": "b"}, {"command": "c"}]
    assert feature_ids(steps, [None, {"feature": True}, {"feature": "2"}]) == []


def test_converted_item_records_its_feature_ids(make_bundle, states):
    run(plate_bundle(make_bundle), with_feature_id(fake()))
    assert states[0].built == {1: [FEATURE_ID]}


def test_fallback_item_records_no_feature_ids(make_bundle, states):
    session = with_feature_id(fake())
    report, _ = run(plate_bundle(make_bundle, second="Mystery"), session)
    assert [i["status"] for i in report.items] == ["sketch", CONVERTED, FALLBACK]
    assert states[0].built == {1: [FEATURE_ID]}


def test_item_that_fails_its_check_records_no_feature_ids(make_bundle, states):
    session = with_feature_id(fake())
    plain = session.effects["solid.extrude"]

    def off(s, params):
        result = plain(s, params)
        s.bodies[params["body_name"]]["volume_mm3"] *= 1.05
        return result

    session.effects["solid.extrude"] = off
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == FALLBACK
    assert states[0].built == {}


def test_context_shares_the_built_map(make_bundle, states):
    run(plate_bundle(make_bundle), with_feature_id(fake()))
    state = states[0]
    assert state.context(1, {"index": 1, "name": "x", "type": "Extrude", "properties": {}, "picks": []}).built is state.built
