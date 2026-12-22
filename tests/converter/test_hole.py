"""Hole to solid.hole: the sizes, the extents, the placement, the tap types and the options that fall back."""
import pytest

from hole_support import context, expr, extent, hole, mapped, participant, placement, point_at, top_sketch
from hole_cases import one, refused

TO_FACE = {"kind": "face", "role": "to", "body_token": "t1", "surface": "Plane", "area_cm2": 2.0,
           "point_cm": [1.0, 0.5, 0.0]}


def test_blind_hole_on_a_face(make_bundle):
    assert one(make_bundle, hole()) == {
        "name": "Hole1", "position": [5.0, 5.0, 10.0], "direction": [0.0, 0.0, -1.0], "type": "simple",
        "diameter": "4 mm", "depth": "5 mm", "tip_angle": "118 deg", "targets": ["Body1"]}


def test_a_flat_bottom_has_the_tip_angle_180(make_bundle):
    assert one(make_bundle, hole(tip_angle=expr("180 deg", 3.14159)))["tip_angle"] == "180 deg"


def test_the_recorded_direction_is_sent(make_bundle):
    """A wrong drill direction cannot come from a SolidCraft default."""
    assert one(make_bundle, hole(position=[0.5, 0.5, 0.0], direction=[0.0, 0.0, 1.0]))["direction"] == [0.0, 0.0, 1.0]


def test_a_hole_without_a_direction_falls_back(make_bundle):
    refused(make_bundle, hole(direction=None), "drill direction")


@pytest.mark.parametrize("kind", ["ThroughAllExtentDefinition", "AllExtentDefinition"])
def test_through_all_has_no_depth_and_no_tip(make_bundle, kind):
    params = one(make_bundle, hole(extent=extent(kind)))
    assert "depth" not in params and "tip_angle" not in params and "to" not in params


def test_counterbore(make_bundle):
    params = one(make_bundle, hole(hole_type="Counterbore", cb_diameter=expr("8 mm", 0.8), cb_depth=expr("3 mm", 0.3)))
    assert (params["type"], params["cb_diameter"], params["cb_depth"]) == ("counterbore", "8 mm", "3 mm")


def test_countersink(make_bundle):
    params = one(make_bundle, hole(hole_type="Countersink", cs_diameter=expr("8 mm", 0.8), cs_angle=expr("90 deg", 1.57)))
    assert (params["type"], params["cs_diameter"], params["cs_angle"]) == ("countersink", "8 mm", "90 deg")


def test_a_position_off_every_face_starts_there(make_bundle):
    assert one(make_bundle, hole(position=[0.5, 0.5, 0.5]))["from_position"] is True


def test_to_a_face(make_bundle):
    params = one(make_bundle, hole(extent=extent("ToEntityExtentDefinition"), picks=[participant(), TO_FACE]))
    assert params["to"] == [10.0, 5.0, 0.0] and "depth" not in params


@pytest.mark.parametrize("pick, target", [
    ({"kind": "plane", "name": "Plane1"}, {"plane": "Plane1"}),
    ({"kind": "construct_point", "name": "Point1"}, {"construct_point": "Point1"}),
    ({"kind": "vertex", "point_cm": [1.0, 0.0, 0.0]}, [10.0, 0.0, 0.0])])
def test_to_a_plane_a_point_or_a_vertex(make_bundle, pick, target):
    picks = [participant(), dict(pick, role="to")]
    assert one(make_bundle, hole(extent=extent("OneSideToExtentDefinition"), picks=picks))["to"] == target


@pytest.mark.parametrize("tip, warned", [("118 deg", True), ("180 deg", False)])
def test_a_pointed_hole_to_an_object_says_that_solidcraft_ends_it_flat(make_bundle, tip, warned):
    value = 3.14159265 if tip == "180 deg" else 2.06
    record = hole(tip_angle=expr(tip, value), extent=extent("ToEntityExtentDefinition"), picks=[participant(), TO_FACE])
    ctx = context(make_bundle, record)
    mapped(ctx)
    assert any("ends a hole to an object flat" in note for note in ctx.warnings) is warned


def test_to_a_body_falls_back(make_bundle):
    picks = [participant(), dict(participant(), role="to")]
    refused(make_bundle, hole(extent=extent("ToEntityExtentDefinition"), picks=picks), "body pick")


def test_an_offset_from_the_target_falls_back(make_bundle):
    record = hole(extent=extent("ToEntityExtentDefinition", offset=expr("1 mm", 0.1)), picks=[participant(), TO_FACE])
    refused(make_bundle, record, "offset")


def test_to_object_from_off_every_face_falls_back(make_bundle):
    record = hole(extent=extent("ToEntityExtentDefinition"), position=[0.5, 0.5, 0.5], picks=[participant(), TO_FACE])
    refused(make_bundle, record, "off every face")


def test_an_unknown_extent_falls_back(make_bundle):
    refused(make_bundle, hole(extent=extent("SomethingElse")), "SomethingElse")


@pytest.mark.parametrize("field, value", [("hole_type", 7), ("tap_type", 7), ("hole_type", None)])
def test_an_unknown_type_falls_back(make_bundle, field, value):
    refused(make_bundle, hole(**{field: value}), field.split("_")[0])


def test_read_errors_fall_back(make_bundle):
    refused(make_bundle, hole(read_errors=["position: RuntimeError"]), "could not read")


def sketch_hole(points, **over):
    over.setdefault("placement", placement("SketchPointsHolePositionDefinition"))
    return hole(sketch_points=points, **over)


def test_sketch_points_on_a_face_keep_the_link_to_the_sketch(make_bundle):
    params = one(make_bundle, sketch_hole([point_at(0.5, 0.5), point_at(1.5, 0.5), point_at(0.4, 0.2)]))
    assert params["sketch"] == "Sketch1" and params["points"] == ["f_p0", "f_c0.center", "f_c1.end"]
    assert "position" not in params and "direction" not in params and params["targets"] == ["Body1"]


def test_sketch_points_off_the_face_are_placed_by_position(make_bundle):
    sketch = top_sketch()
    sketch["transform"][11] = 0.5
    record = sketch_hole([point_at(0.5, 0.5, 0.5), point_at(1.5, 0.5, 0.5)])
    ctx = context(make_bundle, record, sketch=sketch)
    first, second = mapped(ctx)
    assert (first["name"], second["name"]) == ("Hole1", "Hole1 (2)")
    assert first["position"] == [5.0, 5.0, 5.0] and first["from_position"] is True and "sketch" not in first
    assert second["position"] == [15.0, 5.0, 5.0]
    assert any("not linked to the sketch" in note for note in ctx.warnings)


def test_a_direction_out_of_the_face_is_not_placed_on_the_sketch(make_bundle):
    record = sketch_hole([point_at(0.5, 0.5)], direction=[0.0, 0.0, 1.0])
    assert one(make_bundle, record)["direction"] == [0.0, 0.0, 1.0]


def test_a_sketch_point_that_the_record_does_not_hold_is_placed_by_position(make_bundle):
    assert one(make_bundle, sketch_hole([point_at(0.9, 0.9)]))["position"] == [9.0, 9.0, 10.0]


EDGE = {"kind": "edge", "body_token": "t1", "curve": "Line3D", "length_cm": 1.0, "point_cm": [0.0, 0.5, 1.0]}


def test_offsets_from_edges_follow_the_edges(make_bundle):
    record = hole(placement=placement("PlaneAndOffsetsHolePositionDefinition", offset_one=expr("5 mm", 0.5),
                                      offset_two=None),
                  picks=[participant(), dict(EDGE, role="ref1")])
    assert one(make_bundle, record)["references"] == [{"edge": [0.0, 5.0, 10.0], "distance": "5 mm"}]


def test_a_hole_at_the_centre_of_a_circle(make_bundle):
    record = hole(placement=placement("AtCenterHolePositionDefinition"), picks=[participant(), dict(EDGE, role="center")])
    assert one(make_bundle, record)["references"] == [{"circle": [0.0, 5.0, 10.0]}]


@pytest.mark.parametrize("kind", ["OnEdgeHolePositionDefinition", "PlaneAndOffsetsHolePositionDefinition",
                                  "AtCenterHolePositionDefinition"])
def test_a_placement_that_loses_its_link_says_so(make_bundle, kind):
    ctx = context(make_bundle, hole(placement=placement(kind)))
    mapped(ctx)
    assert any("not linked" in note for note in ctx.warnings)


def test_a_hole_at_a_point_has_no_link_to_lose(make_bundle):
    ctx = context(make_bundle, hole())
    mapped(ctx)
    assert ctx.warnings == []
