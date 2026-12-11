"""read_sketch with objects that raise as Fusion does: one unreadable property must not fail the sketch."""
import json
from pathlib import Path

import fusion as fx

import fusion_sketch as fs
from fusion2solidcraft.bundle import validate
from fusion_bundle_export.export_sketches import read_sketch

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "converter" / "fusion2solidcraft" / "schema"
                     / "sketch.schema.json").read_text(encoding="utf-8"))


def valid(data):
    assert validate(data, SCHEMA) == []
    return data


def test_offset_constraint_lists_parents_then_children():
    a, b, c = (fs.line((0, y, 0), (1, y, 0)) for y in (0, 1, 2))
    offset = fx.Obj("OffsetConstraint", parentCurves=fx.Sequence([a]), childCurves=fx.Sequence([b, c]))
    data = valid(read_sketch(0, fs.sketch(curves=[a, b, c], constraints=[offset])))
    assert data["constraints"] == [{"type": "Offset", "entities": ["c0", "c1", "c2"]}]
    assert "read_errors" not in data


def test_elliptical_arc_ends_come_from_its_sketch_points():
    ell = dict(center=fx.P(0), normal=fx.P(0, 0, 1), majorAxis=fx.P(1), majorRadius=2.0, minorRadius=1.0)
    arc = fs.curve("SketchEllipticalArc", fx.Obj("EllipticalArc3D", startAngle=0.0, endAngle=3.0, **ell),
                   ends=(fx.P(2), fx.P(-2, 0.1)))
    geometry = valid(read_sketch(0, fs.sketch(curves=[arc])))["curves"][0]["geometry"]
    assert (geometry["start"], geometry["end"], geometry["end_angle"]) == ([2, 0, 0], [-2, 0.1, 0], 3.0)


def test_unreadable_curve_geometry_is_recorded_and_valid():
    ell = dict(center=fx.P(0), normal=fx.P(0, 0, 1), majorAxis=fx.P(1), majorRadius=2.0, minorRadius=1.0)
    arc = fs.curve("SketchEllipticalArc", fx.Obj("EllipticalArc3D", startAngle=0.0, endAngle=3.0, **ell))
    data = valid(read_sketch(0, fs.sketch(curves=[arc, fs.line((0, 0, 0), (1, 0, 0))])))
    assert data["curves"][0]["type"] == "UnreadableSketchEllipticalArc"
    assert data["curves"][1]["geometry"]["end"] == [1, 0, 0]
    assert data["read_errors"] == ["c0 geometry: AttributeError"]


def test_sketch_on_a_face_keeps_its_transform():
    plane = fx.Raises("3 : referencePlane is a BRefFace - need to roll timeline back before sketch")
    data = valid(read_sketch(2, fs.sketch(plane=plane)))
    assert data["plane"] == {"type": "BRepFace", "name": ""}
    assert data["transform"][3] == 1.0
    assert data["read_errors"] == ["plane: RuntimeError"]


def test_text_with_unreadable_angle_and_position():
    text = fx.Obj("SketchText", text="HI", height=0.5, fontName="Arial", angle=fx.Raises(), position=fx.Raises())
    data = valid(read_sketch(0, fs.sketch(texts=[text])))
    assert data["curves"][0]["geometry"] == {"text": "HI", "height": 0.5, "angle": 0.0, "font": "Arial"}
    assert data["read_errors"] == ["c0 angle: RuntimeError", "c0 position: RuntimeError"]


def test_unreadable_constraint_and_dimension_do_not_fail_the_sketch():
    a = fs.line((0, 0, 0), (1, 0, 0))
    bad_constraint = fx.Obj("HorizontalConstraint", line=fx.Raises())
    good_constraint = fx.Obj("HorizontalConstraint", line=a)
    bad_dimension = fx.Obj("SketchLinearDimension", entityOne=a, parameter=fx.Raises())
    data = valid(read_sketch(0, fs.sketch(curves=[a], constraints=[bad_constraint, good_constraint],
                                          dimensions=[bad_dimension])))
    assert data["constraints"] == [{"type": "Horizontal", "entities": []}, {"type": "Horizontal", "entities": ["c0"]}]
    assert data["dimensions"] == []
    assert data["read_errors"] == ["constraint 0 line: RuntimeError", "dimension 0: RuntimeError"]


def test_text_parameter_without_a_numeric_value_is_skipped_and_recorded():
    from fusion_bundle_export.export_params import read_parameters
    text = fx.Param("TextParam", "'NEW'", 0.0, "", createdBy=None)
    text.__class__ = type("Obj", (type(text),), {"value": property(fx.Raises("3 : Parameter is not numeric type").read)})
    design = fx.FakeDesign([], params=[fx.UserParam("w", "2 mm", 0.2, "mm"), text])
    data = read_parameters(design)
    assert [p["name"] for p in data["parameters"]] == ["w"]
    assert data["read_errors"] == ["TextParam value: RuntimeError"]


def _counting_curve(reference, referenced=None):
    reads = []
    curve = fs.line((0, 0, 0), (1, 0, 0), isReference=reference)
    curve.__class__ = type("Counted", (type(curve),), {
        "referencedEntity": property(lambda self: reads.append(1) or referenced)})
    return curve, reads


def test_referenced_entity_is_read_once_and_only_for_reference_curves():
    plain, plain_reads = _counting_curve(False)
    edge = fx.Obj("BRepEdge", pointOnEdge=fx.P(1, 2, 3), body=fx.Obj("BRepBody", name="B", entityToken="bt"))
    projected, projected_reads = _counting_curve(True, edge)
    data = valid(read_sketch(0, fs.sketch(curves=[plain, projected])))
    assert (len(plain_reads), len(projected_reads)) == (0, 1)
    assert data["curves"][1]["projected_from"]["kind"] == "edge"
