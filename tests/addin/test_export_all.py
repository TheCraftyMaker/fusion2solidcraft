import json
import zipfile
from pathlib import Path

import pytest

import fusion as fx
from fusion2solidcraft.bundle import load_bundle, validate
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.sketch_curves import curve_kind as _curve_kind
from fusion2solidcraft.sketches import sketch_steps
from fusion_bundle_export.common import member
from fusion_bundle_export.export_components import read_components
from fusion_bundle_export.export_params import read_parameters
from fusion_bundle_export.export_sketches import read_sketch
from fusion_bundle_export.export import UnhealthyDesign, check_health, export_design, export_file
from fusion_bundle_export.zipwriter import BundleWriter

SKETCH_SCHEMA = Path(__file__).resolve().parents[2] / "converter" / "fusion2solidcraft" / "schema" / "sketch.schema.json"
GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "broken_message.txt"


def three_item_design():
    return fx.FakeDesign([
        fx.timeline_item("Sketch1", fx.sketch("Sketch1")),
        fx.timeline_item("Extrude1", fx.Obj("ExtrudeFeature")),
        fx.timeline_item("Fillet1", fx.Obj("FilletFeature"), state=3, suppressed=True,
                         group=fx.Obj("TimelineGroup", name="G1")),
    ])


def test_health_gate_writes_nothing(tmp_path):
    items = [fx.timeline_item("S%d" % i, fx.sketch()) for i in range(187)]
    items.append(fx.timeline_item("Extrude42", fx.Obj("ExtrudeFeature"), state=2, message="Profile sketch is missing"))
    design = fx.FakeDesign(items)
    before = design.snapshot()
    with pytest.raises(UnhealthyDesign) as err:
        export_file(design, str(tmp_path / "x.fusion-bundle"), lambda *a: True)
    assert str(err.value) == GOLDEN.read_text(encoding="utf-8").rstrip("\n")
    assert list(tmp_path.iterdir()) == []
    assert design.snapshot() == before


def test_rolled_back_state_without_linked_features_is_unknown():
    design = fx.FakeDesign([fx.timeline_item("Extrude42", fx.Obj("ExtrudeFeature"), state=4)])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == (
        "  0  Extrude42  unknown  unknown state: Extrude42 reports health state 4 (RolledBack)")


def test_rolled_back_state_with_healthy_linked_feature_is_healthy():
    design = fx.open_design([("Extrude42", fx.linked_item("Extrude42", [fx.linked_feature()]))])
    writer = fx.FakeWriter()
    assert export_design(design, writer, lambda *a: True) is True
    item = writer.members[member("timeline.json")]["items"][0]
    assert (item["health"], item["health_message"]) == ("ok", "")
    assert item["linked_features"] == [{"name": "Extrude16", "component": "Window"}]


def test_linked_health_takes_the_worst_state_and_the_messages():
    linked = [fx.linked_feature("A", "W1", state=1, message="Rounded"), fx.linked_feature("B", "W2", state=2, message="Bad"),
              fx.linked_feature("C", "W3")]
    design = fx.open_design([("Extrude42", fx.linked_item("Extrude42", linked))])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == (
        "  0  Extrude42  error  linked feature A (W1): Rounded; linked feature B (W2): Bad")


def test_linked_warning_is_a_warning():
    design = fx.open_design([("Extrude42", fx.linked_item("Extrude42", [fx.linked_feature(state=1, message="Rounded")]))])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == "  0  Extrude42  warning  linked feature Extrude16 (Window): Rounded"


@pytest.mark.parametrize("state, health", [(1, "warning"), (2, "error")])
def test_plain_warning_and_error_states_stay(state, health):
    design = fx.FakeDesign([fx.timeline_item("Extrude1", fx.Obj("ExtrudeFeature"), state=state, message="Text")])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == "  0  Extrude1  %s  Text" % health


def test_timeline_json():
    w = fx.FakeWriter()
    export_design(three_item_design(), w, lambda *a: True)
    items = w.members[member("timeline.json")]["items"]
    assert items[0] == {"index": 0, "name": "Sketch1", "type": "Sketch", "health": "ok", "health_message": "",
                        "suppressed": False, "group": None}
    assert (items[1]["type"], items[1]["group"]) == ("Extrude", None)
    assert items[2] == {"index": 2, "name": "Fillet1", "type": "Fillet", "health": "ok", "health_message": "",
                        "suppressed": True, "group": "G1"}


def test_sketch_curves_and_flags():
    src = fx.Obj("BRepEdge", pointOnEdge=fx.P(5, 5, 5), body=fx.Obj("BRepBody", name="B", entityToken="bodytok"))
    nurbs = fx.nurbs(3, [(0, 0, 0), (1, 1, 0)], [0, 0, 1, 1])
    ell = dict(center=fx.P(0), normal=fx.P(0, 0, 1), majorAxis=fx.P(1), majorRadius=2.0, minorRadius=1.0)
    sk = fx.sketch(
        curves=[
            fx.line((0, 0, 0), (1, 0, 0)),
            fx.curve("SketchArc", fx.Obj("Arc3D", center=fx.P(0), normal=fx.P(0, 0, 1), radius=1.0, startAngle=0.0,
                                         endAngle=1.5, referenceVector=fx.P(1), startPoint=fx.P(1), endPoint=fx.P(0, 1))),
            fx.curve("SketchCircle", fx.Obj("Circle3D", center=fx.P(1, 1), normal=fx.P(0, 0, 1), radius=0.5)),
            fx.curve("SketchEllipticalArc", fx.Obj("EllipticalArc3D", startAngle=0.0, endAngle=1.0, **ell),
                     ends=(fx.P(2), fx.P(0, 1))),
            fx.curve("SketchFittedSpline", nurbs),
            fx.line((0, 0, 0), (0, 1, 0), construction=True),
            fx.line((3, 3, 3), (4, 3, 3), reference=True, referenced=src),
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
    a, b, axis = fx.line((0, 0, 0), (1, 0, 0)), fx.line((0, 1, 0), (1, 1, 0)), fx.line((0, 0.5, 0), (1, 0.5, 0), construction=True)
    sym = fx.Obj("SymmetryConstraint", entityOne=a, entityTwo=b, symmetryLine=axis)
    dim = fx.Obj("SketchLinearDimension", entityOne=a, entityTwo=b,
                 parameter=fx.Param("d1", "body_wall_thickness * 2", 0.4))
    data = read_sketch(0, fx.sketch(curves=[a, b, axis], constraints=[sym], dimensions=[dim]))
    assert data["constraints"] == [{"type": "Symmetry", "entities": ["c0", "c1", "c2"]}]
    assert data["dimensions"][0]["expression"] == "body_wall_thickness * 2"
    assert data["dimensions"][0]["entities"] == ["c0", "c1"]


def test_parameters_owner_and_role():
    ext = fx.Obj("ExtrudeFeature")
    design = fx.FakeDesign(
        [fx.timeline_item("Sketch1", fx.sketch()), fx.timeline_item("Extrude1", ext)],
        params=[fx.Param("body_wall_thickness", "2 mm", 0.2, "mm", user=True),
                fx.Param("d2", "body_wall_thickness * 5", 1.0, "mm", created_by=ext, role="AlongDistance")],
    )
    params = read_parameters(design)["parameters"]
    assert params[0] == {"name": "body_wall_thickness", "kind": "user", "expression": "2 mm", "value": 0.2,
                         "unit": "mm", "owner": None, "role": None}
    assert (params[1]["kind"], params[1]["owner"], params[1]["role"]) == ("model", 1, "AlongDistance")


def test_components_transforms():
    body = fx.Obj("BRepBody", name="Body1", entityToken="native", isLightBulbOn=True, isVisible=True)
    proxy = fx.Obj("BRepBody", name="Body1", entityToken="proxy", nativeObject=body, isLightBulbOn=True, isVisible=True)
    comp = fx.Obj("Component", id="c1", name="Supports", bRepBodies=fx.Coll([proxy]))
    root = fx.Obj("Component", id="c0", name="Body", bRepBodies=fx.Coll([]))
    occ1 = fx.Obj("Occurrence", fullPathName="Supports:1", component=comp, assemblyContext=None,
                  transform2=fx.Matrix(1, 2, 3), isLightBulbOn=True, isVisible=True)
    occ2 = fx.Obj("Occurrence", fullPathName="Window:1", component=comp, assemblyContext=occ1,
                  transform2=fx.Matrix(4, 5, 6), isLightBulbOn=True, isVisible=True)
    data = read_components(fx.FakeDesign([], components=[root, comp], occurrences=[occ1, occ2]))
    assert data["components"][1] == {"id": "c1", "name": "Supports", "bodies": [
        {"token": "native", "name": "Body1", "visible": True, "is_visible": True}]}
    assert [(o["name"], o["parent"], o["transform"][3], o["transform"][11]) for o in data["occurrences"]] == [
        ("Supports:1", None, 1, 3), ("Window:1", "Supports:1", 4, 6)]


def test_components_record_visibility_of_bodies_and_occurrences():
    shown = fx.Obj("BRepBody", name="Plate", isLightBulbOn=True, isVisible=True)
    hidden = fx.Obj("BRepBody", name="Chassis", isLightBulbOn=False, isVisible=False)
    root = fx.Obj("Component", id="c0", name="Body", bRepBodies=fx.Coll([shown, hidden]))
    occ = fx.Obj("Occurrence", fullPathName="Window:1", component=root, assemblyContext=None,
                 transform2=fx.Matrix(), isLightBulbOn=True, isVisible=False)
    data = read_components(fx.FakeDesign([], components=[root], occurrences=[occ]))
    assert [(b["name"], b["visible"], b["is_visible"]) for b in data["components"][0]["bodies"]] == [
        ("Plate", True, True), ("Chassis", False, False)]
    assert (data["occurrences"][0]["visible"], data["occurrences"][0]["is_visible"]) == (True, False)


def test_stop_marks_incomplete(tmp_path):
    design = three_item_design()
    calls = []

    def progress(done, total, label):
        calls.append(done)
        return done < 2

    path = str(tmp_path / "s.fusion-bundle")
    assert export_file(design, path, progress) is False
    manifest = json.loads(zipfile.ZipFile(path).read("manifest.json"))
    assert manifest["complete"] is False
    assert calls == [0, 1, 2]


def test_complete_bundle_loads_back(tmp_path):
    design = three_item_design()
    design.allParameters = fx.Coll([fx.Param("p", "1 mm", 0.1, "mm", user=True)])
    path = str(tmp_path / "ok.fusion-bundle")

    writer = BundleWriter(path)
    assert export_design(design, writer, lambda *a: True, "2707") is True
    bundle = load_bundle(path)
    assert [t.name for t in bundle.timeline] == ["Sketch1", "Extrude1", "Fillet1"]
    assert bundle.sketch(0)["name"] == "Sketch1"
    assert bundle.parameters()[0]["name"] == "p"
    assert bundle.manifest["fusion_version"] == "2707"


def marker_design(items, marker):
    design = fx.FakeDesign([])
    design.timeline = fx.MarkerTimeline(items, marker)
    return design


def test_health_gate_reads_at_end_and_restores_marker():
    items = [fx.MarkerItem("Sketch1", fx.sketch()), fx.MarkerItem("Extrude1", fx.Obj("ExtrudeFeature"))]
    design = marker_design(items, 1)
    check_health(design)
    assert design.timeline.moves == [2, 1]


def test_health_gate_reports_unknown_state_4_at_end_and_restores_marker():
    items = [fx.MarkerItem("Sketch1", fx.sketch()),
             fx.MarkerItem("Extrude42", fx.Obj("ExtrudeFeature"), state=4)]
    design = marker_design(items, 1)
    with pytest.raises(UnhealthyDesign) as err:
        check_health(design)
    assert str(err.value).splitlines()[-1] == "  1  Extrude42  unknown  unknown state: Extrude42 reports health state 4 (RolledBack)"
    assert design.timeline.moves == [2, 1]


def test_health_gate_restores_marker_when_read_raises():
    items = [fx.MarkerItem("Sketch1", fx.sketch())]
    design = marker_design(items, 0)
    del items[0].__dict__["name"]
    with pytest.raises(AttributeError):
        check_health(design)
    assert design.timeline.moves == [1, 0]


def _sketch_errors(data):
    return validate(data, json.loads(SKETCH_SCHEMA.read_text(encoding="utf-8")))


def test_whole_read_phase_runs_with_marker_at_end():
    sk = fx.sketch("Sketch1")
    ext = fx.Obj("ExtrudeFeature")
    items = [fx.MarkerItem("Sketch1", sk, rolled_state=0), fx.MarkerItem("Extrude1", ext, rolled_state=0)]
    design = marker_design(items, 0)
    design.allParameters = fx.Coll([fx.Param("d", "1 mm", 0.1, "mm", created_by=ext, role="AlongDistance")])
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
    curves = [fx.line((0, 0, 0), (1, 0, 0), reference=True, referenced=r) for r in (edge, face, vertex, other)]
    data = read_sketch(0, fx.sketch(curves=curves))
    assert [c["projected_from"] for c in data["curves"][:3]] == [
        {"kind": "edge", "point": [1, 2, 3], "body": "bodytok", "token": edge.entityToken},
        {"kind": "face", "point": [4, 5, 6], "body": "bodytok", "token": face.entityToken},
        {"kind": "vertex", "point": [7, 8, 9], "body": "bodytok", "token": vertex.entityToken},
    ]
    assert data["curves"][3]["projected_from"] is None
    assert _sketch_errors(data) == []


def test_point_references_use_curve_ends_and_origin():
    a = fx.line((0, 0, 0), (1, 0, 0))
    circle = fx.curve("SketchCircle", fx.Obj("Circle3D", center=fx.P(2, 2), normal=fx.P(0, 0, 1), radius=0.5))
    sk = fx.sketch(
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
    a = fx.line((0, 0, 0), (1, 0, 0))
    sk = fx.sketch(curves=[a], points=[free])
    sk.geometricConstraints = fx.Coll([fx.Obj("CoincidentConstraint", point=sk.originPoint, entity=a)])
    data = read_sketch(0, sk)
    assert data["constraints"][0]["entities"] == ["origin", "c0"]
    assert data["points"] == [{"id": "p0", "geometry": [5, 5, 0]}]


def test_unmapped_constraint_keeps_type_and_entities():
    a, b = fx.line((0, 0, 0), (1, 0, 0)), fx.line((0, 1, 0), (1, 1, 0))
    con = fx.Obj("FancyNewConstraint", lineOne=a, curveTwo=b)
    data = read_sketch(0, fx.sketch(curves=[a, b], constraints=[con]))
    assert data["constraints"] == [{"type": "FancyNew", "entities": ["c0", "c1"]}]


def test_unknown_curve_geometry_does_not_abort():
    odd = fx.curve("SketchConicCurve", fx.Obj("Conic"))
    good = fx.line((0, 0, 0), (1, 0, 0))
    data = read_sketch(0, fx.sketch(curves=[odd, good]))
    assert data["curves"][0]["type"] == "SketchConicCurve"
    assert data["curves"][1]["geometry"]["end"] == [1, 0, 0]
    assert _sketch_errors(data) == []
    assert _curve_kind(data["curves"][0]) is None


def test_sketch_round_trip_through_the_converter(tmp_path):
    ell = dict(center=fx.P(0), normal=fx.P(0, 0, 1), majorAxis=fx.P(1), majorRadius=2.0, minorRadius=1.0)
    nurbs = fx.nurbs(2, [(0, 0, 0), (1, 1, 0), (2, 0, 0)], [0, 0, 0, 1, 1, 1])
    edge = fx.Obj("BRepEdge", pointOnEdge=fx.P(5, 5, 5), body=fx.Obj("BRepBody", name="B", entityToken="bt"))
    a = fx.line((0, 0, 0), (1, 0, 0))
    b = fx.line((1, 0, 0), (1, 1, 0))
    sk = fx.sketch(
        curves=[
            a, b,
            fx.curve("SketchArc", fx.Obj("Arc3D", center=fx.P(0), normal=fx.P(0, 0, 1), radius=1.0, startAngle=0.0,
                                         endAngle=1.5, referenceVector=fx.P(1), startPoint=fx.P(1), endPoint=fx.P(0, 1))),
            fx.curve("SketchCircle", fx.Obj("Circle3D", center=fx.P(3, 3), normal=fx.P(0, 0, 1), radius=0.5)),
            fx.curve("SketchEllipse", fx.Obj("Ellipse3D", **ell)),
            fx.curve("SketchFittedSpline", nurbs),
            fx.line((3, 3, 3), (4, 3, 3), reference=True, referenced=edge),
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
