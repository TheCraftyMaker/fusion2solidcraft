import json

import pytest

import fusion as fx
from fusion2solidcraft.bundle import validate
from fusion_bundle_export.export_features import read_feature
from feature_support import SCHEMA, check_schema, full_extrude


def test_sketch_curve_pick_validates_against_the_schema():
    from test_picks import _sketch_with_curves
    _, arc, text = _sketch_with_curves(4)
    rec = read_feature(9, "Split1", "SplitBody", fx.Obj("SplitBodyFeature", isSplittingToolExtended=False,
                                                       splitBodies=fx.Coll([fx.body()]), splittingTool=arc))
    check_schema(rec)
    assert rec["picks"][-1]["kind"] == "sketch_curve"


def test_a_full_extrude_record_validates_and_has_the_offset():
    rec = read_feature(3, "Extrude1", "Extrude", full_extrude())
    check_schema(rec)
    assert rec["properties"]["start_extent"] == {"type": "OffsetStartDefinition",
                                                 "offset": {"expression": "1 mm", "value": 0.1}}
    assert rec["picks"][0]["kind"] == "profile"


@pytest.mark.parametrize("field,value", [("operation", "Weld"), ("extent_type", "Both"), ("has_two_extents", "yes"),
                                         ("is_solid", 1.5)])
def test_the_schema_pins_the_extrude_properties(field, value):
    rec = read_feature(3, "Extrude1", "Extrude", full_extrude())
    rec["properties"][field] = value
    assert validate(rec, json.loads(SCHEMA.read_text(encoding="utf-8"))) != []


def test_other_types_keep_open_properties():
    rec = read_feature(1, "Move1", "Move", fx.Obj("MoveFeature", transform=fx.Matrix(), inputEntities=fx.Coll([])))
    rec["properties"]["anything"] = {"x": 1}
    check_schema(rec)


def test_an_extrude_that_failed_to_read_still_validates():
    rec = read_feature(187, "Extrude42", "Extrude", fx.Obj("ExtrudeFeature", hasTwoExtents=False))
    assert rec["properties"]["read_errors"]
    check_schema(rec)


@pytest.mark.parametrize("key", ["operation", "extent_type", "extent_one"])
def test_an_extrude_record_missing_a_pinned_key_is_refused(key):
    rec = read_feature(3, "Extrude1", "Extrude", full_extrude())
    del rec["properties"][key]
    errors = validate(rec, json.loads(SCHEMA.read_text(encoding="utf-8")))
    assert errors and key in " ".join(errors)
