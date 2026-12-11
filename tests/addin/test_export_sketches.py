import json
from pathlib import Path

import fusion as fx

import fusion_sketch as fs
import fusion_rollback as fr
from fusion2solidcraft.bundle import load_bundle, validate
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.sketch_curves import curve_kind as _curve_kind
from fusion2solidcraft.sketches import sketch_steps
from fusion_bundle_export.common import member
from fusion_bundle_export.export_sketches import read_sketch
from fusion_bundle_export.export import export_design
from fusion_bundle_export.zipwriter import BundleWriter
from export_designs import marker_design


SKETCH_SCHEMA = Path(__file__).resolve().parents[2] / "converter" / "fusion2solidcraft" / "schema" / "sketch.schema.json"


def test_sketch_curves_and_flags():
    src = fx.Obj("BRepEdge", pointOnEdge=fx.P(5, 5, 5), body=fx.Obj("BRepBody", name="B", entityToken="bodytok"))
    nurbs = fs.nurbs(3, [(0, 0, 0), (1, 1, 0)], [0, 0, 1, 1])
    ell = dict(center=fx.P(0), normal=fx.P(0, 0, 1), majorAxis=fx.P(1), majorRadius=2.0, minorRadius=1.0)
    sk = fs.sketch(
        curves=[
            fs.line((0, 0, 0), (1, 0, 0)),
            fs.curve("SketchArc", fx.Obj("Arc3D", center=fx.P(0), normal=fx.P(0, 0, 1), radius=1.0, startAngle=0.0,
                                         endAngle=1.5, referenceVector=fx.P(1), startPoint=fx.P(1), endPoint=fx.P(0, 1))),
            fs.curve("SketchCircle", fx.Obj("Circle3D", center=fx.P(1, 1), normal=fx.P(0, 0, 1), radius=0.5)),
            fs.curve("SketchEllipticalArc", fx.Obj("EllipticalArc3D", startAngle=0.0, endAngle=1.0, **ell),
                     ends=(fx.P(2), fx.P(0, 1))),
            fs.curve("SketchFittedSpline", nurbs),
            fs.line((0, 0, 0), (0, 1, 0), isConstruction=True),
            fs.line((3, 3, 3), (4, 3, 3), isReference=True, referencedEntity=src),
        ],
        texts=[fx.Obj("SketchText", text="HI", height=0.5, angle=0.0, fontName="Arial", position=fx.P(1, 2))],
    )
    data = read_sketch(4, sk)
    by_type = [c["type"] for c in data["curves"]]
    assert by_type == ["SketchLine", "SketchArc", "SketchCircle", "SketchEllipticalArc", "SketchFittedSpline",
                       "SketchLine", "SketchLine", "SketchText"]
    assert data["curves"][0]["geometry"] == {"start": [0, 0, 0], "end": [1, 0, 0]}
    assert data["curves"][1]["geometry"]["end_angle"] == 1.5
    assert data["curves"][3]["geometry"]["major_radius"] == 2.0
    assert data["curves"][4]["geometry"]["degree"] == 3 and data["curves"][4]["geometry"]["weights"] is None
    assert [c["construction"] for c in data["curves"][5:7]] == [True, False]
    proj = data["curves"][6]
    assert proj["reference"] is True
    assert proj["geometry"]["start"] == [3, 3, 3]
    assert proj["projected_from"] == {"kind": "edge", "token": src.entityToken, "point": [5, 5, 5], "body": "bodytok"}
    assert data["curves"][7]["geometry"]["text"] == "HI"
    assert data["transform"][3] == 1.0 and data["transform"][11] == 3.0


def test_sketch_constraints_and_dimension_expressions():
    a, b = fs.line((0, 0, 0), (1, 0, 0)), fs.line((0, 1, 0), (1, 1, 0))
    axis = fs.line((0, 0.5, 0), (1, 0.5, 0), isConstruction=True)
    sym = fx.Obj("SymmetryConstraint", entityOne=a, entityTwo=b, symmetryLine=axis)
    dim = fx.Obj("SketchLinearDimension", entityOne=a, entityTwo=b,
                 parameter=fx.Param("d1", "body_wall_thickness * 2", 0.4))
    data = read_sketch(0, fs.sketch(curves=[a, b, axis], constraints=[sym], dimensions=[dim]))
    assert data["constraints"] == [{"type": "Symmetry", "entities": ["c0", "c1", "c2"]}]
    assert data["dimensions"][0]["expression"] == "body_wall_thickness * 2"
    assert data["dimensions"][0]["entities"] == ["c0", "c1"]


def _sketch_errors(data):
    return validate(data, json.loads(SKETCH_SCHEMA.read_text(encoding="utf-8")))


def test_whole_read_phase_runs_with_marker_at_end():
    sk = fs.sketch("Sketch1")
    ext = fx.Obj("ExtrudeFeature")
    items = [fr.MarkerItem("Sketch1", sk, rolled_state=0), fr.MarkerItem("Extrude1", ext, rolled_state=0)]
    design = marker_design(items, 0)
    design.allParameters = fx.Coll([fx.Param("d", "1 mm", 0.1, "mm", createdBy=ext, role="AlongDistance")])
    w = fx.FakeWriter()
    export_design(design, w, lambda *a: True)
    assert member("sketches/0.json") in w.members
    assert w.members[member("parameters.json")]["parameters"][0]["owner"] == 1
    assert design.timeline.moves[:2] == [2, 0]
    assert design.timeline.markerPosition == 0


def test_projected_from_follows_the_contract():
    body = fx.Obj("BRepBody", name="B", entityToken="bodytok")
    proxy = fx.Obj("BRepBody", name="B", entityToken="proxytok", nativeObject=body)
    edge = fx.Obj("BRepEdge", pointOnEdge=fx.P(1, 2, 3), body=proxy)
    face = fx.Obj("BRepFace", pointOnFace=fx.P(4, 5, 6), body=proxy)
    vertex = fx.Obj("BRepVertex", geometry=fx.P(7, 8, 9), body=proxy)
    other = fx.Obj("SketchLine")
    curves = [fs.line((0, 0, 0), (1, 0, 0), isReference=True, referencedEntity=r) for r in (edge, face, vertex, other)]
    data = read_sketch(0, fs.sketch(curves=curves))
    assert [c["projected_from"] for c in data["curves"][:3]] == [
        {"kind": "edge", "point": [1, 2, 3], "body": "bodytok", "token": edge.entityToken},
        {"kind": "face", "point": [4, 5, 6], "body": "bodytok", "token": face.entityToken},
        {"kind": "vertex", "point": [7, 8, 9], "body": "bodytok", "token": vertex.entityToken},
    ]
    assert data["curves"][3]["projected_from"] is None
    assert _sketch_errors(data) == []


def test_point_references_use_curve_ends_and_origin():
    a = fs.line((0, 0, 0), (1, 0, 0))
    circle = fs.curve("SketchCircle", fx.Obj("Circle3D", center=fx.P(2, 2), normal=fx.P(0, 0, 1), radius=0.5))
    sk = fs.sketch(
        curves=[a, circle],
        constraints=[
            fx.Obj("CoincidentConstraint", point=a.endSketchPoint, entity=circle),
            fx.Obj("CoincidentConstraint", point=a.startSketchPoint, entity=fx.Obj("SketchPoint")),
        ],
        dimensions=[fx.Obj("SketchLinearDimension", entityOne=sk_origin(a), entityTwo=circle.centerSketchPoint,
                           parameter=fx.Param("d1", "3 cm", 3.0))],
    )
    data = read_sketch(0, sk)
    assert data["constraints"][0] == {"type": "Coincident", "entities": ["c0.end", "c1"]}
    assert data["dimensions"][0]["entities"] == ["c0.start", "c1.center"]
    assert data["points"] == []


def sk_origin(a):
    return a.startSketchPoint


def test_origin_and_free_points():
    free = fx.Obj("SketchPoint", geometry=fx.P(5, 5, 0))
    a = fs.line((0, 0, 0), (1, 0, 0))
    sk = fs.sketch(curves=[a], points=[free])
    sk.geometricConstraints = fx.Coll([fx.Obj("CoincidentConstraint", point=sk.originPoint, entity=a)])
    data = read_sketch(0, sk)
    assert data["constraints"][0]["entities"] == ["origin", "c0"]
    assert data["points"] == [{"id": "p0", "geometry": [5, 5, 0]}]


def test_unmapped_constraint_keeps_type_and_entities():
    a, b = fs.line((0, 0, 0), (1, 0, 0)), fs.line((0, 1, 0), (1, 1, 0))
    con = fx.Obj("FancyNewConstraint", lineOne=a, curveTwo=b)
    data = read_sketch(0, fs.sketch(curves=[a, b], constraints=[con]))
    assert data["constraints"] == [{"type": "FancyNew", "entities": ["c0", "c1"]}]


def test_unknown_curve_geometry_does_not_abort():
    odd = fs.curve("SketchConicCurve", fx.Obj("Conic"))
    good = fs.line((0, 0, 0), (1, 0, 0))
    data = read_sketch(0, fs.sketch(curves=[odd, good]))
    assert data["curves"][0]["type"] == "SketchConicCurve"
    assert data["curves"][1]["geometry"]["end"] == [1, 0, 0]
    assert _sketch_errors(data) == []
    assert _curve_kind(data["curves"][0]) is None


def test_sketch_round_trip_through_the_converter(tmp_path):
    ell = dict(center=fx.P(0), normal=fx.P(0, 0, 1), majorAxis=fx.P(1), majorRadius=2.0, minorRadius=1.0)
    nurbs = fs.nurbs(2, [(0, 0, 0), (1, 1, 0), (2, 0, 0)], [0, 0, 0, 1, 1, 1])
    edge = fx.Obj("BRepEdge", pointOnEdge=fx.P(5, 5, 5), body=fx.Obj("BRepBody", name="B", entityToken="bt"))
    a = fs.line((0, 0, 0), (1, 0, 0))
    b = fs.line((1, 0, 0), (1, 1, 0))
    sk = fs.sketch(
        curves=[
            a, b,
            fs.curve("SketchArc", fx.Obj("Arc3D", center=fx.P(0), normal=fx.P(0, 0, 1), radius=1.0, startAngle=0.0,
                                         endAngle=1.5, referenceVector=fx.P(1), startPoint=fx.P(1), endPoint=fx.P(0, 1))),
            fs.curve("SketchCircle", fx.Obj("Circle3D", center=fx.P(3, 3), normal=fx.P(0, 0, 1), radius=0.5)),
            fs.curve("SketchEllipse", fx.Obj("Ellipse3D", **ell)),
            fs.curve("SketchFittedSpline", nurbs),
            fs.line((3, 3, 3), (4, 3, 3), isReference=True, referencedEntity=edge),
        ],
        constraints=[fx.Obj("CoincidentConstraint", point=a.endSketchPoint, entity=b)],
    )
    # The coincident constraint names a point on b: use b's start point.
    sk.geometricConstraints = fx.Coll([fx.Obj("CoincidentConstraint", point=a.endSketchPoint, entity=b.startSketchPoint)])
    design = fx.FakeDesign([fx.timeline_item("Sketch1", sk)])
    path = str(tmp_path / "r.fusion-bundle")

    export_design(design, BundleWriter(path), lambda *a: True)
    bundle = load_bundle(path)
    steps, losses = sketch_steps(0, bundle.sketch(0), ParamMap(bundle.parameters()))
    assert losses == []
    assert any(s["command"] == "sketch.constraint.coincident" for s in steps)
    assert any(s["command"] == "sketch.project" for s in steps)
