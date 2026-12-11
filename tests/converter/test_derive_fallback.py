import pytest

from fusion2solidcraft.convert import convert
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from scfakes import FakeSession
from scshapes import Box, box_mm
from sclive import live_step
from derive_support import TRANSLATE, context, derive_bundle, derive_feature


def fallback_context(bundle, session):
    ctx = context(bundle, session)
    session.checkpoint("cp")
    ctx.bodies.checkpoint("cp")
    return ctx


def test_derive_that_does_not_map_imports_the_source_at_the_transform(tmp_path):
    """The fallback of a Derive has no results/<index>.step. It imports derived/<id>/final.step into the root component
    at the Fusion transform and binds the bodies, with the base-body loss after the not-supported one."""
    from fusion2solidcraft.fallback import apply_fallback
    from fusion2solidcraft.report import Loss

    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    bundle = derive_bundle(tmp_path, feature=derive_feature(transform=TRANSLATE, at_origin=True))
    ctx = fallback_context(bundle, session)
    apply_fallback(ctx, "cp", Loss("fusion/feature.not-supported", 0, "placed at the origin"))
    assert session.calls("import_step") == [("import_step", b"STEP-CHASSIS", ["Chassis"])]
    assert session.calls("batch")[0][1][0]["command"] == "solid.move"
    assert [loss.code for loss in ctx.losses] == ["fusion/feature.not-supported", "fusion/derive.base-body"]
    assert ctx.bodies.sc_name("tk") == "Chassis"


def test_derive_fallback_with_a_wrong_body_count_records_the_loss_and_goes_on(tmp_path):
    from fusion2solidcraft.fallback import apply_fallback
    from fusion2solidcraft.report import Loss

    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 1, 1, 1)), box_mm(Box(0, 0, 0, 1, 1, 1))]
    ctx = fallback_context(derive_bundle(tmp_path), session)
    apply_fallback(ctx, "cp", Loss("fusion/feature.not-supported", 0, "x"))
    assert [loss.code for loss in ctx.losses] == ["fusion/feature.not-supported"]
    assert not ctx.bodies.has("tk")


@pytest.mark.solidcraft
def test_live_derive_placed_at_the_origin_falls_back_to_the_import(solidcraft_cli, tmp_path):
    """The mapper refuses a Derive with is_place_objects_at_origin. The conversion goes on: the fallback imports the
    source into the root component, with both losses."""
    step = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    bundle = derive_bundle(tmp_path, step=step, feature=derive_feature(at_origin=True), export=step)
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(bundle, session, report, lambda *a: None)
        assert report.items[0]["status"] == "fallback"
        assert [loss.code for loss in report.items[0]["losses"]] == ["fusion/feature.not-supported",
                                                                     "fusion/derive.base-body"]
        assert session.body_names() == ["Chassis"] and report.final_check["ok"], report.final_check
    finally:
        session.close()


def test_derive_fallback_that_imports_nothing_says_why_in_the_loss_and_the_warnings(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 1, 1, 1)), box_mm(Box(0, 0, 0, 1, 1, 1))]
    session.step_bodies[b"STEP-ALL"] = []
    report = Report()
    convert(derive_bundle(tmp_path, feature=derive_feature(at_origin=True)), session, report, lambda *a: None)
    item = report.items[0]
    assert item["status"] == "fallback"
    (loss,) = item["losses"]
    assert loss.code == "fusion/feature.not-supported"
    assert "; the fallback imported nothing: the derive source could not be imported as the recorded bodies" in loss.message
    assert any("timeline item 0 (Derived from Chassis v26)" in w and "imported nothing" in w for w in report.warnings)


def test_a_failed_move_of_the_derived_bodies_does_not_repeat_in_the_fallback(tmp_path):
    """The mapper imports and records the loss, then solid.move fails. The fallback must not add the loss again, and
    must not stop the run when the same move fails again."""
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    session.step_bodies[b"STEP-ALL"] = []
    session.fail["solid.move"] = lambda params: True
    report = Report()
    convert(derive_bundle(tmp_path, feature=derive_feature(transform=TRANSLATE)), session, report, lambda *a: None)
    item = report.items[0]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]].count("fusion/derive.base-body") <= 1
    assert "the fallback imported nothing" in item["losses"][-1].message
    assert session.body_names() == []
    assert report.warnings
