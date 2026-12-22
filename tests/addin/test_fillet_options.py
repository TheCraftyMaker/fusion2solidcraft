import pytest

import fusion as fx

from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema, param


def _edge(body, start=(0.0, 0.0, 1.0)):
    edge = fx.edge(body)
    edge.startVertex = fx.Obj("BRepVertex", geometry=fx.P(*start))
    return edge


def _feature(sets, feature_type=0, **over):
    attrs = dict(filletFeatureType=feature_type, isG2=False, isTangentChain=True, isRollingBallCorner=True, edgeSets=fx.Coll(sets))
    attrs.update(over)
    return fx.Obj("FilletFeature", **attrs)


def _set(kind, body=None, **attrs):
    body = body or fx.body()
    attrs.setdefault("continuity", 1)
    attrs.setdefault("isTangentChain", True)
    return fx.Obj(kind, edges=fx.Coll([_edge(body)]), **attrs)


def _read(feature):
    rec = read_feature(2, "Fillet1", "Fillet", feature)
    check_schema(rec)
    return rec["properties"]


@pytest.mark.parametrize("number, name", [(0, "Standard"), (1, "RuleFillet"), (2, "FullRound")])
def test_fillet_type_names_follow_the_api_enum(number, name):
    props = _read(_feature([_set("ConstantRadiusFilletEdgeSet", radius=param("1 mm", 0.1))], number))
    assert props["fillet_feature_type"] == name


def test_chord_length_set_records_the_chord_length():
    props = _read(_feature([_set("ChordLengthFilletEdgeSet", chordLength=param("2 mm", 0.2))]))
    assert props["edge_sets"] == [{"type": "ChordLengthFilletEdgeSet", "radius": None, "continuity": "Tangent",
                                   "chord_length": {"expression": "2 mm", "value": 0.2}}]
    assert "read_errors" not in props


def test_variable_set_records_radii_mid_points_and_the_start_of_the_edge():
    es = _set("VariableRadiusFilletEdgeSet", startRadius=param("1 mm", 0.1), endRadius=param("3 mm", 0.3),
              midRadii=fx.Coll([param("2 mm", 0.2)]), midPositions=fx.Coll([param("0.25", 0.25)]))
    (rec,) = _read(_feature([es]))["edge_sets"]
    assert rec["type"] == "VariableRadiusFilletEdgeSet" and rec["radius"] is None
    assert rec["start_radius"] == {"expression": "1 mm", "value": 0.1}
    assert rec["end_radius"] == {"expression": "3 mm", "value": 0.3}
    assert rec["mid_points"] == [{"position": {"expression": "0.25", "value": 0.25},
                                  "radius": {"expression": "2 mm", "value": 0.2}}]
    assert rec["start_point_cm"] == [0.0, 0.0, 1.0]


def test_asymmetric_set_records_both_distances_and_the_flip():
    es = _set("AsymmetricFilletEdgeSet", offsetOne=param("1 mm", 0.1), offsetTwo=param("3 mm", 0.3), isFlipped=True)
    (rec,) = _read(_feature([es]))["edge_sets"]
    assert rec["offset_one"] == {"expression": "1 mm", "value": 0.1}
    assert rec["offset_two"] == {"expression": "3 mm", "value": 0.3}
    assert rec["is_flipped"] is True


@pytest.mark.parametrize("number, name", [(0, "Connected"), (1, "Tangent"), (2, "Curvature")])
def test_each_set_records_its_continuity(number, name):
    es = _set("ConstantRadiusFilletEdgeSet", radius=param("1 mm", 0.1), continuity=number)
    assert _read(_feature([es]))["edge_sets"][0]["continuity"] == name


def test_a_set_without_a_readable_start_vertex_has_no_start_point_and_records_the_error():
    es = fx.Obj("VariableRadiusFilletEdgeSet", startRadius=param("1 mm", 0.1), endRadius=param("3 mm", 0.3),
                midRadii=fx.Coll([]), midPositions=fx.Coll([]), continuity=1, edges=fx.Coll([fx.edge(fx.body())]))
    props = _read(_feature([es]))
    assert props["edge_sets"][0]["start_point_cm"] is None
    assert any("start" in e for e in props["read_errors"])
