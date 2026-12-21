"""The records of the four pattern features: Rectangular, Circular, Path and Mirror."""
import copy

import pytest

import fusion as fx
import fusion_sketch as fs
from fusion_bundle_export.export_features import read_feature
from fusion_bundle_export.feature_reading import Reader
from fusion_bundle_export.features import PICK_FIELDS, PROPERTIES
from feature_support import SCHEMA, check_schema
from fusion2solidcraft.bundle import validate

INPUT = ("inputEntities", "inputs")


def mp(name, expression, value):
    return fx.Obj("ModelParameter", name=name, expression=expression, value=value)


def elements(*shifts, suppressed=()):
    return fx.Coll([fx.Obj("PatternElement", id=n, isSuppressed=n in suppressed, transform=fx.Matrix(*shift))
                    for n, shift in enumerate(shifts)])


def extrude_feature(name="Extrude1", index=2):
    return fx.Obj("ExtrudeFeature", name=name, timelineObject=fx.Obj("TimelineObject", index=index))


def common(**over):
    attrs = dict(patternEntityType=1, patternComputeOption=0, patternElements=elements((0, 0, 0), (3, 0, 0)),
                 inputEntities=fx.Coll([extrude_feature()]))
    attrs.update(over)
    return attrs


def rectangular(**over):
    attrs = common(quantityOne=mp("d4", "2", 2), quantityTwo=mp("d5", "1", 1), distanceOne=mp("d6", "3 cm", 3.0),
                   distanceTwo=mp("d7", "0 mm", 0.0), directionOne=fx.P(1, 0, 0), directionTwo=fx.P(0, 1, 0),
                   isSymmetricInDirectionOne=False, isSymmetricInDirectionTwo=True, patternDistanceType=1,
                   directionOneEntity=fx.Obj("ConstructionAxis", name="X Axis"), directionTwoEntity=None)
    attrs.update(over)
    return fx.Obj("RectangularPatternFeature", **attrs)


def circular(**over):
    axis = fx.Obj("ConstructionAxis", name="Z Axis",
                  geometry=fx.Obj("InfiniteLine3D", origin=fx.P(1, 2, 3), direction=fx.P(0, 0, 1)))
    attrs = common(quantity=mp("d1", "4", 4), totalAngle=mp("d2", "360 deg", 6.283185307179586), isSymmetric=False, axis=axis)
    attrs.update(over)
    return fx.Obj("CircularPatternFeature", **attrs)


def sketch_curve_entity(index=1):
    line = fs.line((0, 0, 0), (2, 0, 0))
    sk = fs.sketch("S", curves=[line])
    sk.timelineObject = fx.Obj("TimelineObject", index=index)
    line.parentSketch = sk
    line.worldGeometry = fx.Obj("Line3D", startPoint=fx.P(0, 0, 0), endPoint=fx.P(2, 0, 0), evaluator=fx.Obj(
        "CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 2.0),
        getPointAtParameter=lambda t: (True, fx.P(t, 0.0, 0.0))))
    return fx.Obj("PathEntity", entity=line, curve=line.worldGeometry, isOpposedToEntity=True)


def path_pattern(**over):
    attrs = common(quantity=mp("d1", "3", 3), distance=mp("d2", "10 cm", 10.0), startPoint=0.25, isFlipDirection=True,
                   isOrientationAlongPath=True, isSymmetric=False, patternDistanceType=0,
                   path=fx.Coll([sketch_curve_entity()]))
    attrs.update(over)
    return fx.Obj("PathPatternFeature", **attrs)


def mirror(**over):
    plane = fx.Obj("ConstructionPlane", name="XY Plane", entityToken="plane1",
                   geometry=fx.Obj("Plane", origin=fx.P(0, 0, 1), normal=fx.P(0, 0, 1)))
    attrs = dict(inputEntities=fx.Coll([fx.body("B")]), mirrorPlane=plane, isCombine=True,
                 patternComputeOption=1, patternElements=elements((0, 0, 0), (0, 0, 2)))
    attrs.update(over)
    return fx.Obj("MirrorFeature", **attrs)


def record(kind, entity):
    rec = read_feature(5, kind + "1", kind, entity)
    check_schema(rec)
    return rec


@pytest.mark.parametrize("kind", ["RectangularPattern", "CircularPattern", "PathPattern", "Mirror"])
def test_each_type_is_registered_with_a_reader_and_the_input_pick_field(kind):
    assert kind in PROPERTIES
    assert PICK_FIELDS[kind][0] == INPUT


def test_pick_fields_of_the_extra_entities():
    assert PICK_FIELDS["RectangularPattern"][1:] == [("directionOneEntity", "direction_one"),
                                                     ("directionTwoEntity", "direction_two")]
    assert PICK_FIELDS["CircularPattern"][1:] == [("axis", "axis")]
    assert PICK_FIELDS["Mirror"][1:] == [("mirrorPlane", "plane")]
    assert PICK_FIELDS["PathPattern"] == [INPUT]


def test_rectangular_pattern_record():
    rec = record("RectangularPattern", rectangular())
    p = rec["properties"]
    assert p["entity_type"] == "Features" and p["compute_option"] == "Optimized"
    assert p["quantity_one"] == {"expression": "2", "value": 2, "name": "d4"}
    assert p["distance_one"] == {"expression": "3 cm", "value": 3.0, "name": "d6"}
    assert (p["direction_one"], p["direction_two"]) == ([1, 0, 0], [0, 1, 0])
    assert (p["symmetric_one"], p["symmetric_two"], p["distance_type"]) == (False, True, "Spacing")
    assert p["elements"] == [{"id": 0, "suppressed": False, "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]},
                             {"id": 1, "suppressed": False, "transform": [1, 0, 0, 3, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]}]
    assert "read_errors" not in p
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("feature", "inputs"), ("axis", "direction_one")]
    assert rec["picks"][0] == {"kind": "feature", "index": 2, "name": "Extrude1", "role": "inputs"}


def test_an_element_that_is_suppressed_is_recorded():
    p = record("RectangularPattern", rectangular(patternElements=elements((0, 0, 0), (3, 0, 0), suppressed=(1,))))["properties"]
    assert [e["suppressed"] for e in p["elements"]] == [False, True]


@pytest.mark.parametrize("value, name", [(0, "Faces"), (1, "Features"), (2, "Bodies"), (3, "Occurrences"),
                                         (4, "ConstructionGeometry"), (9, 9)])
def test_entity_type_names_with_an_integer_fallback(value, name):
    assert record("RectangularPattern", rectangular(patternEntityType=value))["properties"]["entity_type"] == name


@pytest.mark.parametrize("value, name", [(0, "Optimized"), (1, "Identical"), (2, "Adjust"), (7, 7)])
def test_compute_option_names_with_an_integer_fallback(value, name):
    assert record("RectangularPattern", rectangular(patternComputeOption=value))["properties"]["compute_option"] == name


@pytest.mark.parametrize("value, name", [(0, "Extent"), (1, "Spacing"), (5, 5)])
def test_distance_type_names_with_an_integer_fallback(value, name):
    assert record("RectangularPattern", rectangular(patternDistanceType=value))["properties"]["distance_type"] == name


def test_failed_reads_give_null_and_a_read_error():
    rec = record("RectangularPattern", rectangular(quantityTwo=fx.Raises(), patternElements=fx.Raises(),
                                                   directionTwo=fx.Raises()))
    p = rec["properties"]
    assert (p["quantity_two"], p["elements"], p["direction_two"]) == (None, None, None)
    assert set(p["read_errors"]) == {"quantityTwo: RuntimeError", "patternElements: RuntimeError",
                                     "directionTwo: RuntimeError"}


def test_an_element_without_a_transform_fails_the_elements_read():
    broken = fx.Coll([fx.Obj("PatternElement", id=0, isSuppressed=False)])
    p = record("RectangularPattern", rectangular(patternElements=broken))["properties"]
    assert p["elements"] is None and p["read_errors"] == ["patternElements: AttributeError"]


def test_circular_pattern_record():
    rec = record("CircularPattern", circular())
    p = rec["properties"]
    assert p["quantity"] == {"expression": "4", "value": 4, "name": "d1"}
    assert p["total_angle"]["value"] == pytest.approx(6.283185307179586)
    assert p["symmetric"] is False
    assert p["axis_line"] == {"origin_cm": [1, 2, 3], "direction": [0, 0, 1]}
    assert [k["kind"] for k in rec["picks"]] == ["feature", "axis"]
    assert rec["picks"][1]["role"] == "axis"


def _edge_axis(geometry):
    return fx.Obj("BRepEdge", geometry=geometry)


@pytest.mark.parametrize("axis, expected", [
    (_edge_axis(fx.Obj("Line3D", startPoint=fx.P(1, 1, 1), endPoint=fx.P(1, 1, 4))),
     {"origin_cm": [1, 1, 1], "direction": [0, 0, 3]}),
    (_edge_axis(fx.Obj("Circle3D", center=fx.P(2, 0, 0), normal=fx.P(1, 0, 0))),
     {"origin_cm": [2, 0, 0], "direction": [1, 0, 0]}),
    (_edge_axis(fx.Obj("Arc3D", center=fx.P(0, 2, 0), normal=fx.P(0, 1, 0))),
     {"origin_cm": [0, 2, 0], "direction": [0, 1, 0]}),
    (fx.Obj("BRepFace", geometry=fx.Obj("Cylinder", origin=fx.P(0, 0, 5), axis=fx.P(0, 0, 1))),
     {"origin_cm": [0, 0, 5], "direction": [0, 0, 1]}),
    (fx.Obj("BRepFace", geometry=fx.Obj("Cone", origin=fx.P(0, 0, 1), axis=fx.P(1, 0, 0))),
     {"origin_cm": [0, 0, 1], "direction": [1, 0, 0]}),
    (fx.Obj("BRepFace", geometry=fx.Obj("Torus", origin=fx.P(0, 0, 2), axis=fx.P(0, 1, 0))),
     {"origin_cm": [0, 0, 2], "direction": [0, 1, 0]}),
    (fx.Obj("SketchLine", worldGeometry=fx.Obj("Line3D", startPoint=fx.P(0, 0, 0), endPoint=fx.P(0, 5, 0))),
     {"origin_cm": [0, 0, 0], "direction": [0, 5, 0]}),
], ids=["edge-line", "edge-circle", "edge-arc", "cylinder", "cone", "torus", "sketch-line"])
def test_axis_line_by_entity_type(axis, expected):
    # The axis picks of an edge or a face need an owner body; this test reads the properties only.
    reader = Reader()
    props = PROPERTIES["CircularPattern"](reader, circular(axis=axis))
    assert props["axis_line"] == expected and reader.errors == []


def test_an_unknown_axis_type_gives_null_without_a_read_error():
    reader = Reader()
    props = PROPERTIES["CircularPattern"](reader, circular(axis=fx.Obj("Something")))
    assert props["axis_line"] is None and reader.errors == []


def test_a_failing_axis_gives_null_and_a_read_error():
    reader = Reader()
    props = PROPERTIES["CircularPattern"](reader, circular(axis=fx.Obj("ConstructionAxis", geometry=fx.Raises())))
    assert props["axis_line"] is None and reader.errors == ["axis: RuntimeError"]


def test_path_pattern_record():
    rec = record("PathPattern", path_pattern())
    p = rec["properties"]
    assert p["quantity"]["name"] == "d1" and p["distance"]["expression"] == "10 cm"
    assert (p["start_point"], p["flip"], p["along_path"], p["symmetric"], p["distance_type"]) == (0.25, True, True, False, "Extent")
    assert len(p["path"]) == 1
    assert p["path"][0] == {"kind": "sketch_curve", "sketch_index": 1, "curve_id": "c0", "point": [1.0, 0.0, 0.0],
                            "role": "path", "opposed": True}
    assert "read_errors" not in p


def test_a_path_entity_without_a_reader_nulls_the_path():
    bad = fx.Obj("PathEntity", entity=fx.Obj("Spiral"), isOpposedToEntity=False)
    p = record("PathPattern", path_pattern(path=fx.Coll([sketch_curve_entity(), bad])))["properties"]
    assert p["path"] is None and p["read_errors"] == ["path: Spiral"]


def test_a_failing_path_entity_nulls_the_path():
    curve = fx.Obj("SketchLine", parentSketch=fx.Raises())
    p = record("PathPattern", path_pattern(path=fx.Coll([fx.Obj("PathEntity", entity=curve, isOpposedToEntity=False)])))["properties"]
    assert p["path"] is None and p["read_errors"] == ["path: SketchLine"]


def test_a_path_that_does_not_read_nulls_the_path():
    p = record("PathPattern", path_pattern(path=fx.Raises()))["properties"]
    assert p["path"] is None and p["read_errors"] == ["path: RuntimeError"]


def test_mirror_record():
    rec = record("Mirror", mirror())
    p = rec["properties"]
    assert p["entity_type"] == "Bodies" and p["is_combine"] is True and p["compute_option"] == "Identical"
    assert p["plane_geometry"] == {"origin_cm": [0, 0, 1], "normal": [0, 0, 1]}
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("body", "inputs"), ("plane", "plane")]


@pytest.mark.parametrize("entity, name", [
    (fx.body(), "Bodies"),
    (fx.face(fx.body()), "Faces"),
    (fx.Obj("Occurrence", name="O", component=fx.Obj("Component", name="C")), "Occurrences"),
    (fx.Obj("ConstructionPlane", name="P", geometry=fx.Obj("Plane", origin=fx.P(0), normal=fx.P(0, 0, 1))),
     "ConstructionGeometry"),
    (extrude_feature(), "Features"),
    (fx.Obj("Joint"), None),
])
def test_mirror_entity_type_comes_from_the_first_input(entity, name):
    props = PROPERTIES["Mirror"](Reader(), mirror(inputEntities=fx.Coll([entity])))
    assert props["entity_type"] == name


def test_mirror_with_no_input_has_a_null_entity_type():
    p = record("Mirror", mirror(inputEntities=fx.Coll([])))["properties"]
    assert p["entity_type"] is None


def test_mirror_plane_geometry_of_a_planar_face():
    face = fx.Obj("BRepFace", body=fx.body(), pointOnFace=fx.P(0), area=1.0,
                  geometry=fx.Obj("Plane", origin=fx.P(1, 2, 3), normal=fx.P(1, 0, 0)))
    p = record("Mirror", mirror(mirrorPlane=face))["properties"]
    assert p["plane_geometry"] == {"origin_cm": [1, 2, 3], "normal": [1, 0, 0]}


def test_mirror_plane_geometry_of_a_curved_face_is_null():
    face = fx.face(fx.body(), surface="Cylinder")
    assert record("Mirror", mirror(mirrorPlane=face))["properties"]["plane_geometry"] is None


def test_a_failed_plane_read_gives_null_and_a_read_error():
    plane = fx.Obj("ConstructionPlane", name="P", entityToken="t", geometry=fx.Raises())
    p = record("Mirror", mirror(mirrorPlane=plane))["properties"]
    assert p["plane_geometry"] is None and p["read_errors"] == ["mirrorPlane: RuntimeError"]


def test_an_occurrence_input_is_a_pick():
    occ = fx.Obj("Occurrence", name="Window:1", component=fx.Obj("Component", name="Window"))
    rec = record("RectangularPattern", rectangular(inputEntities=fx.Coll([occ]), patternEntityType=3))
    assert rec["picks"][0] == {"kind": "occurrence", "name": "Window:1", "component": "Window", "role": "inputs"}


# The record schema pins the shape of each reader's output.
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


def test_a_compute_option_that_does_not_read_is_null_without_a_read_error():
    p = record("Mirror", mirror(patternComputeOption=fx.Raises()))["properties"]
    assert p["compute_option"] is None and "read_errors" not in p


def test_mirror_elements_that_do_not_read_are_null_without_a_read_error():
    p = record("Mirror", mirror(patternElements=fx.Raises()))["properties"]
    assert p["elements"] is None and "read_errors" not in p


def test_pattern_elements_that_do_not_read_give_a_read_error():
    p = record("CircularPattern", circular(patternElements=fx.Raises()))["properties"]
    assert p["elements"] is None and p["read_errors"] == ["patternElements: RuntimeError"]
