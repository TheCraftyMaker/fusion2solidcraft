"""A cut or join of a body's own faces that SolidCraft refuses goes again as an offset of those faces, once
(police station item 190, Extrude20)."""

import pytest

from fusion2solidcraft.report import FEATURE_GEOMETRY_DIFFERS, FEATURE_NOT_SUPPORTED
from scbundles import Extent, extrude_feature, profile_pick
from scfakes import StepFailed
from convert_support import fake, grow, run, second_extrude_bundle

REFUSAL = "SMLib boolean: operation: SMLib's result is not a closed solid"
TOP_FACE = {"kind": "face", "role": "profile", "token": "f1", "body_token": "t1", "surface": "Plane",
            "point_cm": [1.0, 0.5, 0.5], "area_cm2": 2.0}
TOPOLOGY = {"body": "Body1", "edges": [], "faces": [
    {"index": 0, "name": "top", "surface_type": "plane", "plane_normal": [0, 0, 1], "point": [10, 5, 5],
     "centroid": [10, 5, 5], "area": 200.0}]}
BODY = {"kind": "body", "role": "participant", "token": "t1", "name": "Body1", "component": "Body"}


def offset(session, params):
    return grow(session, dict(params, operation="join"))


def refusing(message=REFUSAL):
    """A session that refuses every cut and join of solid.extrude, and offsets faces."""
    session = fake()
    session.topo["Body1"] = TOPOLOGY
    session.fail["solid.extrude"] = lambda params: params["operation"] != "new" and StepFailed(0, message)
    session.effects["solid.offset_face"] = offset
    return session


def bundle(make_bundle, operation="Cut", distance=("-3 mm", -0.3), picks=None):
    return second_extrude_bundle(make_bundle, extrude_feature(2, "Extrude2", operation, extent=Extent(one=distance),
                                                              picks=picks or [TOP_FACE, BODY]))


def offsets(session):
    return [s["params"] for _, steps in session.calls("batch") for s in steps if s["command"] == "solid.offset_face"]


@pytest.mark.parametrize("operation, distance", [("Cut", ("-3 mm", -0.3)), ("Join", ("3 mm", 0.3))])
def test_a_refused_extrude_of_a_body_face_goes_again_as_an_offset(make_bundle, operation, distance):
    session = refusing()
    report, _ = run(bundle(make_bundle, operation, distance), session)
    assert report.items[2]["status"] == "converted"
    assert offsets(session) == [{"name": "Extrude2", "body": "Body1", "faces": [[10.0, 5.0, 5.0]],
                                 "distance": distance[0]}]
    assert any("Extrude2" in w and "solid.offset_face" in w and "not a closed solid" in w for w in report.warnings)


def assert_no_offset(report, session):
    """The item falls back with SolidCraft's refusal as its loss, and no offset ran."""
    assert report.items[2]["status"] == "fallback" and offsets(session) == []
    assert "not a closed solid" in report.items[2]["losses"][0].message


@pytest.mark.parametrize("operation, distance", [("Cut", ("3 mm", 0.3)), ("Join", ("-3 mm", -0.3))])
def test_an_extrude_away_from_the_side_it_changes_is_not_an_offset(make_bundle, operation, distance):
    session = refusing()
    report, _ = run(bundle(make_bundle, operation, distance), session)
    assert_no_offset(report, session)


OTHER_BODY = dict(BODY, token="t9", name="Body9")


@pytest.mark.parametrize("picks", [[profile_pick(), BODY], [TOP_FACE], [TOP_FACE, BODY, OTHER_BODY], [TOP_FACE, OTHER_BODY]],
                         ids=["sketch", "all bodies", "two targets", "the face of another body"])
def test_an_extrude_that_is_not_of_faces_of_its_only_target_is_not_an_offset(make_bundle, monkeypatch, picks):
    monkeypatch.setattr("fusion2solidcraft.mappers.extrude_bodies.resolve_body", lambda ctx, pick: pick["name"])
    session = refusing()
    report, _ = run(bundle(make_bundle, picks=picks), session)
    assert_no_offset(report, session)


@pytest.mark.parametrize("changed", [
    {"taper_angle_one": {"expression": "5 deg", "value": 0.0873}},
    {"start_extent": {"type": "OffsetStartDefinition", "offset": {"expression": "1 mm", "value": 0.1}}},
    {"extent_type": "Symmetric", "extent_one": {"type": "DistanceExtentDefinition", "isFullLength": True,
                                                "distance": {"expression": "-3 mm", "value": -0.3}}},
], ids=["taper", "start offset", "symmetric"])
def test_an_extrude_with_another_option_is_not_an_offset(make_bundle, changed):
    session = refusing()
    record = extrude_feature(2, "Extrude2", "Cut", extent=Extent(one=("-3 mm", -0.3)), picks=[TOP_FACE, BODY], **changed)
    report, _ = run(second_extrude_bundle(make_bundle, record), session)
    assert_no_offset(report, session)


def test_no_offset_without_a_fusion_body_to_check_it_against(make_bundle):
    session = refusing()
    record = extrude_feature(2, "Extrude2", "Cut", extent=Extent(one=("-3 mm", -0.3)), picks=[TOP_FACE, BODY])
    report, _ = run(second_extrude_bundle(make_bundle, record, recorded=(1,)), session)
    assert_no_offset(report, session)


def test_the_offset_follows_a_longer_cut_that_is_refused_too(make_bundle):
    session = refusing("the result keeps faces that bound no material")
    report, _ = run(bundle(make_bundle), session)
    assert report.items[2]["status"] == "converted" and len(offsets(session)) == 1
    assert not any("0.05 mm" in w for w in report.warnings)


def test_a_refused_offset_keeps_the_first_message(make_bundle):
    session = refusing()
    session.fail["solid.offset_face"] = lambda params: StepFailed(0, "no certified bound")
    report, _ = run(bundle(make_bundle), session)
    loss = report.items[2]["losses"][0]
    assert report.items[2]["status"] == "fallback" and loss.code == FEATURE_NOT_SUPPORTED
    assert "not a closed solid" in loss.message and len(offsets(session)) == 1


def test_an_offset_with_another_shape_falls_back_and_names_both_reasons(make_bundle):
    session = refusing()

    def off(session, params):
        result = offset(session, params)
        session.bodies["Body1"]["volume_mm3"] *= 1.05
        return result

    session.effects["solid.offset_face"] = off
    report, _ = run(bundle(make_bundle), session)
    loss = report.items[2]["losses"][0]
    assert report.items[2]["status"] == "fallback" and loss.code == FEATURE_GEOMETRY_DIFFERS
    assert "volume" in loss.message and "not a closed solid" in loss.message and loss.suggestion == "solid.extrude"
    assert not any("solid.offset_face" in w for w in report.warnings)
