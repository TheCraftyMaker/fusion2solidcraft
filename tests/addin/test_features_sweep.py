"""Sweep: the path, the guide rail, the orientation, the twist, the taper and the distances."""
import pytest

import fusion as fx
import fusion_sketch as fs
from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema, param


def path_entity(a=(0, 0, 0), b=(2, 0, 0), sketch_index=1, opposed=False):
    line = fs.line(a, b)
    sk = fs.sketch("S", curves=[line])
    sk.timelineObject = fx.Obj("TimelineObject", index=sketch_index)
    line.parentSketch = sk
    world = fx.Obj("Line3D", startPoint=fx.P(*a), endPoint=fx.P(*b), evaluator=fx.Obj(
        "CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 1.0),
        getPointAtParameter=lambda t: (True, fx.P(*[p + (q - p) * t for p, q in zip(a, b)]))))
    line.worldGeometry = world
    return fx.Obj("PathEntity", entity=line, curve=fx.Obj("NurbsCurve3D"), isOpposedToEntity=opposed)


def path(*entities, closed=False):
    found = fx.Coll(entities or [path_entity()])
    found.isClosed = closed
    return found


def circle_profile(center=(0, 0, 0), radius=0.5, loops=1):
    """A sketch profile of `loops` circular loops."""
    prof = fs.profile()
    geometry = fx.Obj("Circle3D", center=fx.P(*center), radius=radius)
    entity = fx.Obj("SketchCircle", worldGeometry=geometry)
    loop = fx.Obj("ProfileLoop", profileCurves=fx.Coll([fx.Obj("ProfileCurve", sketchEntity=entity)]))
    prof.profileLoops = fx.Coll([loop] * loops)
    return prof


def sweep(**over):
    attrs = dict(operation=3, isSolid=True, orientation=1, taperAngle=param("0 deg", 0.0), twistAngle=param("0 deg", 0.0),
                 distanceOne=param("1", 1.0), distanceTwo=None, path=path(), guideRail=None, guideSurfaces=fx.Coll([]),
                 profileScaling=0, profile=circle_profile(), participantBodies=fx.Coll([]))
    attrs.update(over)
    return fx.Obj("SweepFeature", **attrs)


def record(**over):
    rec = read_feature(4, "Sweep1", "Sweep", sweep(**over))
    check_schema(rec)
    return rec


def test_plain_sweep_record():
    rec = record()
    p = rec["properties"]
    assert p["operation"] == "NewBody" and p["is_solid"] is True and p["orientation"] == "Perpendicular"
    assert p["distance_one"] == {"expression": "1", "value": 1.0} and p["distance_two"] is None
    assert p["guide_rail"] is None and p["guide_surfaces"] == 0 and p["path_closed"] is False
    assert [(k["kind"], k["curve_id"], k["sketch_index"], k["opposed"]) for k in p["path"]] == [("sketch_curve", "c0", 1, False)]
    assert [(k["kind"], k["role"]) for k in rec["picks"]] == [("profile", "profile")]
    assert "read_errors" not in p


def test_parallel_orientation_is_named():
    assert record(orientation=0)["properties"]["orientation"] == "Parallel"


def test_twist_and_taper_are_expressions():
    p = record(twistAngle=param("turn", 0.5), taperAngle=param("-5 deg", -0.0872664626))["properties"]
    assert p["twist_angle"] == {"expression": "turn", "value": 0.5}
    assert p["taper_angle"]["value"] == pytest.approx(-0.0872664626)


def test_both_sides_give_two_distances():
    p = record(distanceTwo=param("0.5", 0.5))["properties"]
    assert p["distance_two"]["value"] == 0.5


def test_guide_rail_is_recorded_with_its_scaling():
    rail = path(path_entity((0, 1, 0), (2, 2, 0), sketch_index=3))
    p = record(guideRail=rail, profileScaling=1)["properties"]
    assert [(k["kind"], k["sketch_index"]) for k in p["guide_rail"]] == [("sketch_curve", 3)]
    assert p["profile_scaling"] == "Stretch"


def test_guide_surfaces_are_counted():
    face = fx.face(fx.body(), surface="Plane")
    assert record(guideSurfaces=fx.Coll([face, face]))["properties"]["guide_surfaces"] == 2


def test_circle_profile_and_straight_path_give_the_taper_data():
    p = record(path=path(path_entity((0, 0, 0), (4, 0, 0))), profile=circle_profile((0, 0, 0), 0.5))["properties"]
    assert p["taper_circle"] == {"center_cm": [0, 0, 0], "radius_cm": 0.5}
    assert p["path_line"] == {"start_cm": [0, 0, 0], "end_cm": [4, 0, 0]}


@pytest.mark.parametrize("over", [dict(profile=circle_profile(loops=2)), dict(profile=fs.profile())])
def test_a_profile_that_is_not_one_circle_has_no_taper_circle(over):
    p = record(**over)["properties"]
    assert p["taper_circle"] is None and "read_errors" not in p


def test_a_path_of_two_curves_has_no_path_line():
    two = path(path_entity(), path_entity((2, 0, 0), (2, 2, 0)))
    assert record(path=two)["properties"]["path_line"] is None


def test_a_surface_sweep_is_flagged():
    assert record(isSolid=False)["properties"]["is_solid"] is False


def test_an_unreadable_path_curve_is_a_read_error():
    bad = fx.Obj("PathEntity", entity=fx.Obj("SketchPoint"), isOpposedToEntity=False, curve=None)
    rec = record(path=path(bad))
    assert rec["properties"]["path"] is None
    assert any(e.startswith("path:") for e in rec["properties"]["read_errors"])


@pytest.mark.parametrize("over", [dict(guideRail=path(path_entity((0, 1, 0), (2, 2, 0)))),
                                  dict(guideSurfaces=fx.Coll([fx.Obj("BRepFace")]))])
def test_a_guided_sweep_reads_no_orientation_twist_or_taper(over):
    # Fusion raises for the orientation of a sweep with a guide rail or surface.
    p = record(orientation=fx.Raises(), twistAngle=fx.Raises(), taperAngle=fx.Raises(), **over)["properties"]
    assert "read_errors" not in p
    assert p["orientation"] is None and p["twist_angle"] is None and p["taper_angle"] is None
