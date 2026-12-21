"""The record of a Mirror feature: its plane, the combine flag and the type of its input entities."""
import fusion as fx
import pytest
from fusion_bundle_export.feature_reading import Reader
from fusion_bundle_export.features import PROPERTIES
from pattern_fakes import extrude_feature, mirror, record, rectangular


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


def test_a_compute_option_that_does_not_read_is_null_without_a_read_error():
    p = record("Mirror", mirror(patternComputeOption=fx.Raises()))["properties"]
    assert p["compute_option"] is None and "read_errors" not in p


def test_mirror_elements_that_do_not_read_are_null_without_a_read_error():
    p = record("Mirror", mirror(patternElements=fx.Raises()))["properties"]
    assert p["elements"] is None and "read_errors" not in p
