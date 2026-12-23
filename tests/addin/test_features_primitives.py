"""Box, Cylinder, Sphere, Torus and Coil give no sizes in the Fusion API: the record holds their faces."""
import pytest

import fusion as fx
import fusion_rollback as fr
from feature_support import check_schema, param
from fusion_bundle_export.export_features import export_features, read_feature


def circle(center, radius):
    return fx.Obj("BRepEdge", geometry=fx.Obj("Circle3D", center=fx.P(*center), radius=radius))


def face(surface, point, normal, box, edges=(), **geometry):
    evaluator = fx.Obj("SurfaceEvaluator", getNormalAtPoint=lambda p: (True, fx.P(*normal)))
    return fx.Obj("BRepFace", pointOnFace=fx.P(*point), evaluator=evaluator, boundingBox=fx.bounding_box(*box),
                  edges=fx.Coll(edges), geometry=fx.Obj(surface, **geometry))


def plane(point, normal, box):
    return face("Plane", point, normal, box)


def primitive(kind, *faces):
    return fx.Obj("%sFeature" % kind, faces=fx.Coll(faces))


def read(kind, *faces):
    record = read_feature(3, kind + "1", kind, primitive(kind, *faces))
    check_schema(record)
    return record["properties"]


def test_box_record_holds_each_face():
    p = read("Box", plane((1, 1, 2), (0, 0, 1), ((0, 0, 2), (2, 3, 2))))
    assert p["faces"] == [{"surface": "Plane", "point_cm": [1, 1, 2], "normal": [0, 0, 1], "box_cm": [0, 0, 2, 2, 3, 2],
                           "circles": []}]


def test_cylinder_record_holds_the_axis_and_the_circles():
    side = face("Cylinder", (1, 0, 1), (1, 0, 0), ((-1, -1, 0), (1, 1, 2)), [circle((0, 0, 0), 1.0), circle((0, 0, 2), 1.0)],
                origin=fx.P(0, 0, 0), axis=fx.P(0, 0, 1), radius=1.0)
    [f] = read("Cylinder", side)["faces"]
    assert f["origin_cm"] == [0, 0, 0] and f["axis"] == [0, 0, 1] and f["radius_cm"] == 1.0
    assert f["circles"] == [{"center_cm": [0, 0, 0], "radius_cm": 1.0}, {"center_cm": [0, 0, 2], "radius_cm": 1.0}]


def test_sphere_record():
    ball = face("Sphere", (1, 0, 0), (1, 0, 0), ((-1, -1, -1), (1, 1, 1)), origin=fx.P(0, 0, 0), radius=1.0)
    [f] = read("Sphere", ball)["faces"]
    assert f["origin_cm"] == [0, 0, 0] and f["radius_cm"] == 1.0 and "axis" not in f


def test_torus_record():
    ring = face("Torus", (6, 0, 0), (1, 0, 0), ((-6, -6, -1), (6, 6, 1)), origin=fx.P(0, 0, 0), axis=fx.P(0, 0, 1),
                majorRadius=5.0, minorRadius=1.0)
    [f] = read("Torus", ring)["faces"]
    assert f["radius_cm"] == 5.0 and f["minor_radius_cm"] == 1.0 and f["axis"] == [0, 0, 1]


def test_coil_record_holds_its_faces():
    cap = plane((2, 0, 0), (0, -1, 0), ((1.5, 0, -0.5), (2.5, 0, 0.5)))
    assert [f["surface"] for f in read("Coil", cap)["faces"]] == ["Plane"]


def test_a_face_that_does_not_read_is_a_read_error():
    broken = fx.Obj("BRepFace", pointOnFace=fx.Raises())
    p = read("Box", broken)
    assert p["faces"] is None and any("faces" in e for e in p["read_errors"])


def pipe(**over):
    owner = fx.body()
    path = fx.Coll([fx.Obj("PathEntity", entity=fx.edge(owner), isOpposedToEntity=False)])
    path.isClosed = False
    attrs = {"operation": 3, "path": path, "distanceOne": param("1", 1.0), "distanceTwo": None, "sectionType": 0,
             "sectionSize": param("10 mm", 1.0), "isHollow": False, "sectionThickness": None, "participantBodies": fx.Coll([])}
    attrs.update(over)
    return fx.Obj("PipeFeature", **attrs)


def test_pipe_record():
    record = read_feature(3, "Pipe1", "Pipe", pipe())
    check_schema(record)
    p = record["properties"]
    assert p["operation"] == "NewBody" and p["section_type"] == "Circular" and p["is_hollow"] is False
    assert p["section_size"] == {"expression": "10 mm", "value": 1.0} and p["section_thickness"] is None
    assert [c["kind"] for c in p["path"]] == ["edge"] and p["path_closed"] is False


def test_hollow_square_pipe_record():
    record = read_feature(3, "Pipe1", "Pipe", pipe(sectionType=1, isHollow=True, sectionThickness=param("1 mm", 0.1),
                                                   operation=1, participantBodies=fx.Coll([fx.body("Plate")])))
    check_schema(record)
    p = record["properties"]
    assert p["section_type"] == "Square" and p["section_thickness"]["value"] == pytest.approx(0.1)
    assert [(k["kind"], k["role"]) for k in record["picks"]] == [("body", "participant")]


def test_the_faces_are_read_with_the_marker_after_the_feature():
    top = plane((1, 1, 2), (0, 0, 1), ((0, 0, 2), (2, 3, 2)))
    box = fr.RolledFeature("BoxFeature", gates={"faces": "after"}, faces=fx.Coll([top]))
    design = fr.open_design([("Box1", box)])
    writer = fx.FakeWriter()
    assert export_features(design, writer, lambda *a: True) is True
    props = writer.members["designs/root/features/0.json"]["properties"]
    assert [f["surface"] for f in props["faces"]] == ["Plane"] and "read_errors" not in props
    assert design.timeline.markerPosition == 1
