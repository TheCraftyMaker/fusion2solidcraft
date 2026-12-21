"""A cut whose tool ends exactly on the far face of the body is refused by SMLib. The tool goes 0.05 mm further, once
(Chassis item 9, Extrude9)."""

from fusion2solidcraft.report import FEATURE_NOT_SUPPORTED
from scbundles import Extent, extrude_feature, rect_sketch, timeline_item
from scfakes import StepFailed
from scshapes import box_cm
from convert_support import PLATE, TALLER, fake, run

REFUSAL = "SMLib boolean: the result of two solids keeps faces that bound no material: every region of it is void"


def refusing_first(session, message=REFUSAL, times=1):
    seen = []

    def check(params):
        if params["operation"] == "new":
            return False
        seen.append(params["distance"])
        if len(seen) <= times:
            return StepFailed(0, message)
        return False

    session.fail["solid.extrude"] = check
    return seen


def _bundle(make_bundle, operation, distance):
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Extrude2", "Extrude")]
    features = {1: extrude_feature(1, "Extrude1"),
                2: extrude_feature(2, "Extrude2", operation, extent=Extent(one=distance))}
    results = {1: [box_cm("t1", "Body1", PLATE)], 2: [box_cm("t1", "Body1", TALLER)]}
    return make_bundle(timeline, features=features, sketches={0: rect_sketch(0)}, results=results,
                       steps={1: b"STEP-1", 2: b"STEP-2"})


def test_refused_cut_goes_again_with_a_tool_0_05_mm_longer(make_bundle):
    session = fake()
    seen = refusing_first(session)
    report, _ = run(_bundle(make_bundle, "Cut", ("-3 mm", -0.3)), session)
    assert report.items[2]["status"] == "converted"
    assert seen == ["-3 mm", "(-3 mm) - 0.05 mm"]
    assert any("0.05 mm" in w and "Extrude2" in w for w in report.warnings)


def test_a_positive_distance_gets_longer_in_the_positive_direction(make_bundle):
    session = fake()
    seen = refusing_first(session)
    run(_bundle(make_bundle, "Cut", ("3 mm", 0.3)), session)
    assert seen == ["3 mm", "(3 mm) + 0.05 mm"]


def test_another_refusal_is_not_tried_again(make_bundle):
    session = fake()
    seen = refusing_first(session, message="SMLib boolean: merging the other operand into the primary")
    report, _ = run(_bundle(make_bundle, "Cut", ("-3 mm", -0.3)), session)
    assert report.items[2]["status"] == "fallback"
    assert len(seen) == 1


def test_a_join_is_not_tried_again(make_bundle):
    session = fake()
    seen = refusing_first(session)
    report, _ = run(_bundle(make_bundle, "Join", ("3 mm", 0.3)), session)
    assert report.items[2]["status"] == "fallback"
    assert len(seen) == 1


def test_a_second_refusal_keeps_the_first_message(make_bundle):
    session = fake()
    seen = refusing_first(session, times=2)
    report, _ = run(_bundle(make_bundle, "Cut", ("-3 mm", -0.3)), session)
    loss = report.items[2]["losses"][0]
    assert report.items[2]["status"] == "fallback" and loss.code == FEATURE_NOT_SUPPORTED
    assert "keeps faces that bound no material" in loss.message
    assert len(seen) == 2


def test_no_warning_when_the_longer_cut_fails_the_check(make_bundle):
    session = fake()
    refusing_first(session)
    from convert_support import grow

    def off(session, params):
        result = grow(session, params)
        session.bodies["Body1"]["volume_mm3"] *= 1.05
        return result

    session.effects["solid.extrude"] = off
    report, _ = run(_bundle(make_bundle, "Cut", ("-3 mm", -0.3)), session)
    assert report.items[2]["status"] == "fallback"
    assert not any("0.05 mm" in w for w in report.warnings)
