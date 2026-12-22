"""The record schema of the four pattern features pins the shape of each reader's output."""
import copy

import fusion as fx
import pytest
from feature_support import SCHEMA
from fusion2solidcraft.bundle import validate
from pattern_fakes import (
    circular,
    extrude_feature,
    mirror,
    path_pattern,
    record,
    rectangular,
)


def _records():
    return [record("RectangularPattern", rectangular()), record("CircularPattern", circular()),
            record("PathPattern", path_pattern()), record("Mirror", mirror())]


@pytest.mark.parametrize("rec", _records(), ids=lambda r: r["type"])
def test_a_missing_required_property_fails_the_schema(rec):
    for key in rec["properties"]:
        if key == "entity_type":
            continue  # a record without it is the empty record of an older add-in
        broken = copy.deepcopy(rec)
        del broken["properties"][key]
        assert validate(broken, SCHEMA), "%s without %s passed" % (rec["type"], key)


@pytest.mark.parametrize("kind, key, bad", [
    ("RectangularPattern", "quantity_one", "two"),
    ("RectangularPattern", "direction_one", [1, 0]),
    ("RectangularPattern", "symmetric_one", "yes"),
    ("RectangularPattern", "distance_type", "Both"),
    ("RectangularPattern", "entity_type", "Things"),
    ("RectangularPattern", "compute_option", "Fast"),
    ("RectangularPattern", "elements", [{"id": 1, "suppressed": False, "transform": [1, 2]}]),
    ("RectangularPattern", "elements", [{"id": "a", "suppressed": False, "transform": [0] * 16}]),
    ("CircularPattern", "axis_line", {"origin_cm": [0, 0, 0]}),
    ("CircularPattern", "total_angle", {"expression": "1"}),
    ("PathPattern", "start_point", "half"),
    ("PathPattern", "path", [{"curve_id": "c0"}]),
    ("Mirror", "plane_geometry", {"normal": [0, 0, 1]}),
    ("Mirror", "is_combine", 1),
])
def test_a_bad_value_fails_the_schema(kind, key, bad):
    makers = {"RectangularPattern": rectangular, "CircularPattern": circular, "PathPattern": path_pattern, "Mirror": mirror}
    rec = record(kind, makers[kind]())
    rec["properties"][key] = bad
    assert validate(rec, SCHEMA)


def test_a_null_value_passes_the_schema():
    rec = record("PathPattern", path_pattern())
    for key in rec["properties"]:
        if key not in ("read_errors", "unreadable_picks"):
            rec["properties"][key] = None
    assert validate(rec, SCHEMA) == []


def test_the_new_pick_kinds_pass_the_schema():
    rec = record("Mirror", mirror(inputEntities=fx.Coll([extrude_feature(), fx.Obj("Occurrence", name="O", component=fx.Obj(
        "Component", name="C"))])))
    assert [p["kind"] for p in rec["picks"][:2]] == ["feature", "occurrence"]
    rec["picks"][0]["index"] = "two"
    assert validate(rec, SCHEMA)
