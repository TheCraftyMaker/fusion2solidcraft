"""Point constraints, the round and tangent dimensions, driven dimensions and relations to a surface."""
import pytest

from fusion2solidcraft.sketch_dimensions import far_edges, orientation
from sketch_fixtures import built, fixture_sketch, messages, params_of
from sketch_records import PMAP, curve, sketch


def dimensions(index):
    made = built(*fixture_sketch("sketch_dimensions", index))
    assert messages(made) == []
    return params_of(made, "sketch.dimension")


def test_horizontal_and_vertical_points():
    made = built(*fixture_sketch("sketch_dimensions", 0))
    assert params_of(made, "sketch.constraint.horizontal") == [{"points": ["c1.center", "c2.center"]}]
    assert params_of(made, "sketch.constraint.vertical") == [{"points": ["c2.center", "c3.center"]}]


def test_ellipse_and_concentric_dimensions():
    assert dimensions(2) == [
        {"entities": ["e1"], "value": "major", "type": "major"},
        {"entities": ["e1"], "value": "major / 2", "type": "minor"},
        {"entities": ["c1"], "value": "10.00 mm", "type": "diameter"},
        {"entities": ["c1", "c2"], "value": "ring"},
    ]


def test_tangent_distances_name_the_circles_measured_to_the_far_edge():
    assert dimensions(4) == [
        {"entities": ["f_c0", "c1"], "value": "gap"},
        {"entities": ["f_c0", "c2"], "value": "55.00 mm", "far": ["c2"]},
        {"entities": ["c1", "c2"], "value": "20.00 mm"},
    ]


def test_linear_diameter_and_driven_dimensions():
    assert dimensions(6) == [
        {"entities": ["f_c0", "f_c1"], "value": "across", "type": "diameter"},
        {"entities": ["f_c1.start", "f_c1.end"], "driven": True, "orientation": "aligned"},
    ]


CIRCLES = [curve("a", "SketchCircle", {"center": [0, 0, 0], "radius": 1}),
           curve("b", "SketchCircle", {"center": [10, 0, 0], "radius": 2})]


@pytest.mark.parametrize("value, far", [(7, []), (9, ["a"]), (11, ["b"]), (13, ["a", "b"]), (8, None)])
def test_the_value_of_a_tangent_distance_tells_its_edges(value, far):
    assert far_edges({"entities": ["a", "b"], "value": value}, sketch(CIRCLES)) == far


def test_a_tangent_distance_with_an_unexplained_value_is_a_loss():
    dim = {"type": "TangentDistance", "entities": ["a", "b"], "expression": "80 mm", "value": 8}
    made = built(sketch(CIRCLES, dimensions=[dim]), PMAP)
    assert params_of(made, "sketch.dimension") == [] and "which edges" in messages(made)[0]


@pytest.mark.parametrize("value, expected", [(5, None), (3, "horizontal"), (4, "vertical"), (2, None)])
def test_a_record_without_an_orientation_has_the_axis_of_its_value(value, expected):
    line = curve("a", "SketchLine", {"start": [0, 0, 0], "end": [3, 4, 0]})
    assert orientation({"type": "Linear", "entities": ["a.start", "a.end"], "value": value}, sketch([line])) == expected


def test_relations_to_a_surface_go_to_its_projected_line():
    made = built(*fixture_sketch("sketch_surface", 2))
    assert params_of(made, "sketch.project") == [
        {"ref": {"plane": "YZ"}, "construction": True},
        {"ref": {"face": [20.0, 10.0, 10.0], "body": "Body1"}, "construction": True},
    ]
    assert params_of(made, "sketch.constraint.coincident") == [{"a": "f_c0.start", "b": "l1"}]
    assert params_of(made, "sketch.constraint.collinear") == [{"a": "f_c1", "b": "l2"}]
    assert params_of(made, "sketch.constraint.perpendicular") == [{"a": "f_c3", "b": "l2"}]
    assert [d["entities"] for d in params_of(made, "sketch.dimension")] == [["f_c0.end", "l2"], ["f_c4", "l2"]]
    assert messages(made) == []


def test_a_relation_to_a_curved_face_is_a_loss():
    record, params = fixture_sketch("sketch_surface", 2)
    faces = [r["surface"] for r in record["constraints"] + record["dimensions"] if r.get("surface", {}).get("kind") == "face"]
    for face in faces:
        face["surface"] = "Cylinder"
    made = built(record, params)
    assert len(messages(made)) == len(faces) and all("not flat" in m for m in messages(made))
