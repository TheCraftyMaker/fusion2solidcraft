"""Thread: the thread data, the end that a length is measured from, the threaded faces and their ends."""
import math

import pytest

import fusion as fx

from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema, param

from test_features_hole import thread_info


def circle(z, radius=0.3):
    """The evaluator of a full circle of `radius` around the Z axis at height z."""
    points = [fx.P(radius, 0, z), fx.P(0, radius, z), fx.P(-radius, 0, z), fx.P(0, -radius, z)]
    evaluator = fx.Obj("CurveEvaluator3D", getParameterExtents=lambda: (True, 0, 4),
                       getPointAtParameter=lambda t: (True, points[int(t) % 4]))
    return fx.Obj("BRepEdge", evaluator=evaluator)


def cylinder(low=0.0, high=2.0, axis=(0, 0, 1)):
    body = fx.body()
    geometry = fx.Obj("Cylinder", origin=fx.P(0, 0, 0), axis=fx.P(*axis), radius=0.3)
    edges = fx.Coll([circle(high), circle(low)])
    return fx.Obj("BRepFace", body=body, pointOnFace=fx.P(0.3, 0, 1), area=3.77, geometry=geometry, edges=edges)


def thread(faces=None, **over):
    faces = [cylinder()] if faces is None else faces
    attrs = dict(threadInfo=thread_info(isInternal=False), isModeled=False, isFullLength=True, isRightHanded=True,
                 threadLength=param("8 mm", 0.8), threadOffset=param("2 mm", 0.2), threadLocation=1,
                 inputCylindricalFaces=fx.Coll(faces))
    attrs.update(over)
    return fx.Obj("ThreadFeature", **attrs)


def read(entity):
    record = read_feature(3, "Thread1", "Thread", entity)
    check_schema(record)
    assert "read_errors" not in record["properties"]
    return record


def test_a_full_length_thread_record():
    record = read(thread())
    p = record["properties"]
    assert p["thread"]["designation"] == "M6x1" and p["thread"]["is_full_length"] is True
    assert p["thread"]["length"] is None and p["location"] is None
    assert p["faces"] == [{"low_cm": [0, 0, 0.0], "high_cm": [0, 0, 2.0]}]
    assert [(q["kind"], q["role"], q["surface"]) for q in record["picks"]] == [("face", "face", "Cylinder")]


@pytest.mark.parametrize("value, name", [(0, "HighEnd"), (1, "LowEnd")])
def test_a_thread_with_a_length_records_the_end_it_starts_from(value, name):
    p = read(thread(isFullLength=False, threadLocation=value))["properties"]
    assert p["location"] == name
    assert p["thread"]["length"] == {"expression": "8 mm", "value": 0.8}
    assert p["thread"]["offset"] == {"expression": "2 mm", "value": 0.2}


def test_low_and_high_follow_the_axis_of_the_cylinder():
    p = read(thread(faces=[cylinder(axis=(0, 0, -1))]))["properties"]
    assert p["faces"] == [{"low_cm": [0, 0, 2.0], "high_cm": [0, 0, 0.0]}]


def test_the_ends_of_a_face_that_is_cut_at_a_slant():
    def at(t):
        return fx.P(0.3 * math.cos(t), 0.3 * math.sin(t), 2.0 + 0.3 * math.cos(t - math.pi / 16))

    evaluator = fx.Obj("CurveEvaluator3D", getParameterExtents=lambda: (True, 0, 2 * math.pi),
                       getPointAtParameter=lambda t: (True, at(t)))
    slanted = cylinder()
    slanted.edges = fx.Coll([fx.Obj("BRepEdge", evaluator=evaluator), circle(0.0)])
    assert read(thread(faces=[slanted]))["properties"]["faces"][0]["high_cm"][2] == pytest.approx(2.3, abs=1e-3)


def test_each_face_of_a_thread_is_recorded():
    record = read(thread(faces=[cylinder(), cylinder(1.0, 3.0)]))
    assert [f["high_cm"][2] for f in record["properties"]["faces"]] == [2.0, 3.0]
    assert len(record["picks"]) == 2


def test_a_face_that_does_not_read_is_reported():
    broken = cylinder()
    broken.edges = None
    record = read_feature(3, "Thread1", "Thread", thread(faces=[broken]))
    assert record["properties"]["read_errors"] and record["properties"]["faces"] == []
