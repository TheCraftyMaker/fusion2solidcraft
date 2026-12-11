import copy

from fusion2solidcraft.bundle import _load_schema, validate
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.sketches import sketch_steps

SCHEMA = _load_schema("sketch")
Z = [0.0, 0.0, 1.0]


def task3_sketch():
    """A record shaped like the add-in's export_sketches output."""
    return {
        "index": 4,
        "name": "Sketch5",
        "plane": {"type": "ConstructionPlane", "name": "XY", "token": "tok-plane"},
        "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
        "curves": [
            {"id": "c0", "type": "SketchLine", "construction": False, "reference": False, "projected_from": None,
             "geometry": {"start": [0, 0, 0], "end": [1, 0, 0]}},
            {"id": "c1", "type": "SketchArc", "construction": False, "reference": False, "projected_from": None,
             "geometry": {"center": [0, 0, 0], "normal": Z, "radius": 1.0, "start_angle": 0.0, "end_angle": 1.5707963267948966,
                          "reference_vector": [1, 0, 0], "start": [1, 0, 0], "end": [0, 1, 0]}},
            {"id": "c2", "type": "SketchCircle", "construction": True, "reference": False, "projected_from": None,
             "geometry": {"center": [3, 3, 0], "normal": Z, "radius": 0.5}},
            {"id": "c3", "type": "SketchEllipse", "construction": False, "reference": False, "projected_from": None,
             "geometry": {"center": [5, 5, 0], "normal": Z, "major_axis": [1, 0, 0], "major_radius": 1.0, "minor_radius": 0.5}},
            {"id": "c4", "type": "SketchEllipticalArc", "construction": False, "reference": False, "projected_from": None,
             "geometry": {"center": [5, 5, 0], "normal": Z, "major_axis": [1, 0, 0], "major_radius": 1.0, "minor_radius": 0.5,
                          "start_angle": 0.0, "end_angle": 1.0, "start": [6, 5, 0], "end": [5, 5.5, 0]}},
            {"id": "c5", "type": "SketchFittedSpline", "construction": False, "reference": False, "projected_from": None,
             "geometry": {"degree": 3, "control_points": [[0, 2, 0], [1, 3, 0], [2, 3, 0], [3, 2, 0]],
                          "knots": [0, 0, 0, 0, 1, 1, 1, 1], "weights": None, "periodic": False, "closed": False}},
            {"id": "c6", "type": "SketchText", "construction": False, "reference": False, "projected_from": None,
             "geometry": {"text": "A", "height": 0.5, "angle": 0.0, "font": "Arial", "position": [0, 0, 0]}},
            {"id": "c7", "type": "SketchLine", "construction": False, "reference": True,
             "projected_from": {"kind": "edge", "point": [0.5, 0.0, 0.25], "body": "tok-body", "token": "tok-edge"},
             "geometry": {"start": [0, 0, 0], "end": [1, 0, 0]}},
        ],
        "points": [{"id": "p0", "geometry": [9, 9, 0]}],
        "constraints": [{"type": "Horizontal", "entities": ["c0"]}],
        "dimensions": [{"type": "Linear", "entities": ["c0"], "expression": "10 mm", "value": 1.0}],
    }


def test_task3_sketch_validates_and_maps():
    record = task3_sketch()
    assert validate(record, SCHEMA) == []
    steps, losses = sketch_steps(4, record, ParamMap([]))
    commands = [s["command"] for s in steps]
    assert commands == [
        "sketch.create",
        "sketch.line",
        "sketch.arc.center_point",
        "sketch.circle.center",
        "sketch.ellipse",
        "sketch.spline.control_knots",
        "sketch.spline.control_knots",
        "sketch.project",
        "sketch.point",
        "sketch.constraint.horizontal",
        "sketch.dimension",
        "sketch.finish",
    ]
    assert steps[7]["params"] == {"ref": {"edge": [5.0, 0.0, 2.5]}}
    assert steps[5]["params"]["degree"] == 2 and steps[5]["params"]["weights"][0] == 1.0
    assert steps[6]["params"]["knots"] == [0, 0, 0, 0, 1, 1, 1, 1]
    assert sorted((l.code, l.index) for l in losses) == [("fusion/feature.not-supported", 4)]


def test_old_projected_from_shape_is_refused():
    for old in ({"edge": [0.5, 0, 0]}, {"type": "BRepEdge", "token": "t", "point": [0, 0, 0]}):
        record = task3_sketch()
        record["curves"][7]["projected_from"] = old
        assert validate(record, SCHEMA), old


def test_schema_refuses_malformed_geometry_and_transform():
    cases = []
    bad = task3_sketch()
    del bad["curves"][0]["geometry"]["end"]
    cases.append(bad)
    bad = task3_sketch()
    bad["curves"][5]["geometry"].pop("knots")
    cases.append(bad)
    bad = task3_sketch()
    bad["transform"] = [1, 0, 0]
    cases.append(bad)
    bad = task3_sketch()
    bad["plane"] = {}
    cases.append(bad)
    bad = task3_sketch()
    bad["curves"][7]["projected_from"]["kind"] = "solid"
    cases.append(bad)
    bad = task3_sketch()
    del bad["curves"][1]["geometry"]["start_angle"]
    cases.append(bad)
    bad = task3_sketch()
    bad["curves"][2]["type"] = "SketchLine"
    cases.append(bad)
    bad = task3_sketch()
    del bad["curves"][4]["geometry"]["end_angle"]
    cases.append(bad)
    bad = task3_sketch()
    bad["curves"][0]["type"] = "SketchFixedSpline"
    cases.append(bad)
    bad = task3_sketch()
    bad["curves"][5]["type"] = "SketchLine"
    cases.append(bad)
    for record in cases:
        assert validate(copy.deepcopy(record), SCHEMA)


def test_offset_curves_dimension_with_full_entity_list():
    record = task3_sketch()
    record["curves"] = [
        {"id": "c0", "type": "SketchLine", "construction": False, "reference": False, "projected_from": None,
         "geometry": {"start": [0, 0, 0], "end": [2, 0, 0]}},
        {"id": "c1", "type": "SketchLine", "construction": False, "reference": False, "projected_from": None,
         "geometry": {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}},
    ]
    record["constraints"] = [{"type": "Offset", "entities": ["c0", "c1"]}]
    record["dimensions"] = [{"type": "OffsetCurves", "entities": ["c0", "c1"], "expression": "3 mm", "value": 0.3}]
    record["points"] = []
    assert validate(record, SCHEMA) == []
    steps, losses = sketch_steps(4, record, ParamMap([]))
    assert losses == []
    assert [s["command"] for s in steps] == ["sketch.create", "sketch.line", "sketch.offset", "sketch.finish"]
    assert steps[2]["params"]["distance"] == "3 mm"
