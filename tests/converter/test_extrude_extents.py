import pytest

from fusion2solidcraft.bundle import _load_schema, validate
from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from scshapes import Box, box_cm
from scbundles import Extent, extrude_feature
from extrude_support import PARAMS, context, mapped


def test_extrude_two_sided_cut(make_bundle):
    feature = extrude_feature(1, "Slot", "Cut", extent=Extent("TwoSides", one=("2 mm", 0.2), two=("3 mm", 0.3)))
    p = mapped(context(make_bundle, feature, []))
    assert p["operation"] == "cut"
    assert p["distance"] == "2 mm" and p["distance2"] == "3 mm"
    assert "direction" not in p and "targets" not in p


def test_extrude_two_sided_record_from_the_add_in(make_bundle):
    """The add-in's record of a TwoSides join: both extents carry a distance, the second taper is set."""
    feature = extrude_feature(1, "Rib", "Join", extent=Extent("TwoSides", one=("-detail_depth", -0.1), two=("2 mm", 0.2)))
    assert validate(feature, _load_schema("feature")) == []
    assert feature["properties"]["extent_one"]["distance"] and feature["properties"]["extent_two"]["distance"]
    p = mapped(context(make_bundle, feature, [], params=PARAMS[:1]))
    assert (p["operation"], p["distance"], p["distance2"]) == ("join", "-detail_depth", "2 mm")


def test_extrude_symmetric(make_bundle):
    one = {"type": "DistanceExtentDefinition", "distance": {"expression": "4 mm", "value": 0.4}, "isFullLength": True}
    feature = extrude_feature(1, "Rib", extent=Extent("Symmetric"), extent_one=one)
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", Box(0, 0, -2, 1, 1, 2))]))
    assert p["direction"] == "symmetric" and p["convention"] == "total_distance" and p["distance"] == "4 mm"
    one["isFullLength"] = False
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", Box(0, 0, -2, 1, 1, 2))]))
    assert p["convention"] == "legacy_per_side"


def test_extrude_symmetric_without_full_length_does_not_map(make_bundle):
    one = {"type": "DistanceExtentDefinition", "distance": {"expression": "4 mm", "value": 0.4}}
    feature = extrude_feature(1, "Rib", extent=Extent("Symmetric"), extent_one=one)
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert "isFullLength" in err.value.reason


@pytest.mark.parametrize("direction, expected", [("Positive", None), ("Negative", "negative")])
def test_extrude_through_all(make_bundle, direction, expected):
    feature = extrude_feature(1, "Hole", "Cut", extent_one={"type": "AllExtentDefinition", "direction": direction})
    p = mapped(context(make_bundle, feature, []))
    assert p["through_all"] is True and p.get("direction") == expected and "distance" not in p


@pytest.mark.parametrize("extent", [{"type": "AllExtentDefinition"},
                                    {"type": "AllExtentDefinition", "direction": "Symmetric"}])
def test_extrude_through_all_without_a_side_does_not_map(make_bundle, extent):
    with pytest.raises(NotMapped):
        MAPPERS["Extrude"](context(make_bundle, extrude_feature(1, "Hole", "Cut", extent_one=extent), []))


def test_extrude_distance_uses_parameter_expression(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent=Extent(one=("2 mm", 0.2)))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))], params=PARAMS))
    assert p["distance"] == "detail_depth * 2"


def test_extrude_formula_without_unit_uses_the_value(make_bundle):
    feature = extrude_feature(1, "Extrude1", extent=Extent(one=("2*3", 0.6)))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))]))
    assert p["distance"] == "6.0 mm"


def test_extrude_start_offset(make_bundle):
    feature = extrude_feature(1, "Extrude1", start_extent={"type": "OffsetStartDefinition", "offset": {"expression": "1 mm", "value": 0.1}})
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))]))
    assert p["start_offset"] == "1 mm"
