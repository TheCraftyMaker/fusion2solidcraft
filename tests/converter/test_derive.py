import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from fusion_bundle_export.zipwriter import BundleWriter
from scfakes import FakeSession
from scshapes import Box, box_mm
from scbundles import FIELDS
from sclive import live_step

TRANSLATE = [1, 0, 0, 5.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def against(value, name):
    """Errors of value against one definition of the feature schema."""
    schema = _load_schema("feature")
    return validate(value, {"$ref": "#/definitions/" + name, "definitions": schema["definitions"]})


def derive_feature(transform=None, at_origin=False, bodies=None):
    bodies = [{"token": "tk", "name": "Chassis", "component": "Body"}] if bodies is None else bodies
    props = {"source": {"design_id": "urn_chassis", "name": "Chassis v26", "version": 26,
                        "step": "derived/urn_chassis/final.step"},
             "bodies": bodies, "is_place_objects_at_origin": at_origin, "transform": transform}
    return {"index": 0, "name": "Derived from Chassis v26", "type": "Derive", "properties": props, "picks": []}


def derive_bundle(tmp_path, step=b"STEP-CHASSIS", feature=None, export=b"STEP-ALL", components=None):
    """A bundle with one Derive item at index 0, made with the add-in's BundleWriter. Fusion derives only from a saved
    design, so no fixture bundle has one."""
    writer = BundleWriter(str(tmp_path / "derive.fusion-bundle"))
    item = {"index": 0, "name": "Derived from Chassis v26", "type": "Derive", "health": "ok", "health_message": "",
            "suppressed": False, "group": None}
    writer.add_json("designs/d1/timeline.json", {"items": [item]})
    writer.add_json("designs/d1/features/0.json", feature or derive_feature())
    writer.add_json("designs/d1/parameters.json", {"parameters": []})
    writer.add_json("designs/d1/components.json", {"components": components or [{"id": "c1", "name": "Body"}],
                                                          "occurrences": []})
    writer.add_bytes("derived/urn_chassis/final.step", step)
    writer.add_bytes("export.step", export)
    return load_bundle(writer.finish(True, FIELDS))


def context(bundle, session):
    return FeatureContext(bundle=bundle, index=0, feature=bundle.feature(0), bodies=BodyMap(),
                          params=ParamMap([]), session=session)


def test_derive_record_matches_its_schema_definition(tmp_path):
    bundle = derive_bundle(tmp_path)
    assert against(bundle.feature(0)["properties"], "derive_properties") == []
    assert against(derive_feature(transform=TRANSLATE)["properties"], "derive_properties") == []
    broken = derive_feature()["properties"]
    del broken["bodies"]
    assert against(broken, "derive_properties") != []


def test_derive_imports_with_transform_and_loss(tmp_path):
    """The body takes its recorded name and token, the transform moves it by 50 mm, and the loss is recorded."""
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    ctx = context(derive_bundle(tmp_path, feature=derive_feature(transform=TRANSLATE)), session)
    steps = MAPPERS["Derive"](ctx)
    assert session.calls("import_step") == [("import_step", b"STEP-CHASSIS", ["Chassis"])]
    assert steps == [{"command": "solid.move", "params": {"bodies": ["Chassis"], "name": "Derived from Chassis v26",
                                                          "matrix": [1, 0, 0, 50.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]}}]
    assert [loss.code for loss in ctx.losses] == ["fusion/derive.base-body"]
    assert ctx.bodies.sc_name("tk") == "Chassis" and ctx.bodies.find("Body", "Chassis") == "tk"


def test_derive_of_a_held_name_moves_and_binds_the_renamed_body(tmp_path):
    """SolidCraft refuses the name of a removed body, so the import gives `Chassis (2)`: the move, the body map and a
    warning use that name."""
    session = FakeSession()
    session.held_names = {"Chassis"}
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    ctx = context(derive_bundle(tmp_path, feature=derive_feature(transform=TRANSLATE)), session)
    steps = MAPPERS["Derive"](ctx)
    assert steps[0]["params"]["bodies"] == ["Chassis (2)"]
    assert ctx.bodies.sc_name("tk") == "Chassis (2)"
    assert [w for w in ctx.warnings if "'Chassis (2)'" in w and "'Chassis'" in w] != []


def test_derive_whose_import_is_refused_does_not_map(tmp_path):
    from fusion2solidcraft.session import ImportRefused

    session = FakeSession()
    session.import_error = ImportRefused("the STEP file is refused")
    ctx = context(derive_bundle(tmp_path), session)
    with pytest.raises(NotMapped, match="the STEP file is refused"):
        MAPPERS["Derive"](ctx)
    assert not ctx.bodies.has("tk")


def test_derive_without_transform_is_the_identity(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    assert MAPPERS["Derive"](context(derive_bundle(tmp_path), session)) == []


def test_derive_with_a_different_body_count_does_not_map(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 1, 1, 1)), box_mm(Box(0, 0, 0, 1, 1, 1))]
    with pytest.raises(NotMapped, match="imported"):
        MAPPERS["Derive"](context(derive_bundle(tmp_path), session))


def test_derive_placed_at_the_origin_does_not_map(tmp_path):
    bundle = derive_bundle(tmp_path, feature=derive_feature(at_origin=True))
    with pytest.raises(NotMapped, match="origin"):
        MAPPERS["Derive"](context(bundle, FakeSession()))


def test_derive_without_bodies_does_not_map(tmp_path):
    with pytest.raises(NotMapped, match="no derived bodies"):
        MAPPERS["Derive"](context(derive_bundle(tmp_path, feature=derive_feature(bodies=[])), FakeSession()))


@pytest.mark.solidcraft
@pytest.mark.parametrize("transform, x0", [(None, 0.0), (TRANSLATE, 50.0)])
def test_live_derive_imports_the_source(solidcraft_cli, tmp_path, transform, x0):
    """A STEP that SolidCraft wrote stands for the source design. The body is imported as Chassis at the transform."""
    step = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    bundle = derive_bundle(tmp_path, step=step, feature=derive_feature(transform=transform), export=step)
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(bundle, session, report, lambda *a: None)
        assert report.items[0]["status"] == "converted"
        assert [loss.code for loss in report.items[0]["losses"]] == ["fusion/derive.base-body"]
        bodies = {b["name"]: b for b in session.measure()["bodies"]}
        assert list(bodies) == ["Chassis"]
        assert bodies["Chassis"]["bbox"]["min"][0] == pytest.approx(x0)
        assert bodies["Chassis"]["volume_mm3"] == pytest.approx(1000.0)
    finally:
        session.close()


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


def chassis_components(**visibility):
    return [{"id": "c1", "name": "Body", "bodies": [dict({"token": "tk", "name": "Chassis"}, **visibility)]}]


def hidden_chassis_run(tmp_path, components, session=None):
    """The police station case: Fusion hides Chassis, so export.step holds no body."""
    session = session or FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    session.step_bodies.setdefault(b"STEP-NONE", [])
    bundle = derive_bundle(tmp_path, export=b"STEP-NONE", components=components)
    report = Report()
    convert(bundle, session, report, lambda *a: None)
    return report, session


def test_final_compare_leaves_out_a_body_that_is_hidden_in_fusion(tmp_path):
    report, session = hidden_chassis_run(tmp_path, chassis_components(visible=False, is_visible=False))
    assert report.final_check == {"ok": True, "reasons": [],
                                  "notes": ["hidden in Fusion, not in export.step: Chassis"]}
    assert session.hidden == ["Chassis"]
    assert session.log[-2:] == [("restore", "final-compare"), ("hide_bodies", ["Chassis"])]
    assert report.to_json()["final_check"]["notes"] == ["hidden in Fusion, not in export.step: Chassis"]


def test_hidden_body_is_still_in_the_design_when_the_compare_has_a_real_difference(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-NONE"] = [box_mm(Box(0, 0, 0, 1, 1, 1))]
    report, _ = hidden_chassis_run(tmp_path, chassis_components(visible=False, is_visible=False), session)
    assert report.final_check["ok"] is False
    assert "body count 0 in SolidCraft, 1 in export.step" in report.final_check["reasons"][0]
    assert report.final_check["notes"] == ["hidden in Fusion, not in export.step: Chassis"]


def test_visible_body_is_compared_and_nothing_is_hidden(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-NONE"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    report, session = hidden_chassis_run(tmp_path, chassis_components(visible=True, is_visible=True), session)
    assert report.final_check["ok"] is True, report.final_check
    assert session.calls("hide_bodies") == []


def test_bundle_without_visibility_keys_behaves_as_before(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-NONE"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    report, session = hidden_chassis_run(tmp_path, chassis_components(), session)
    assert report.final_check["ok"] is True, report.final_check
    assert session.calls("hide_bodies") == []


def test_a_body_that_is_off_only_by_its_light_bulb_is_not_in_the_export(tmp_path):
    """`visible` False with `is_visible` missing counts as hidden too, because the light bulb is off."""
    report, _ = hidden_chassis_run(tmp_path, chassis_components(visible=False))
    assert report.final_check["notes"] == ["hidden in Fusion, not in export.step: Chassis"]


def test_a_failed_hide_is_a_note_and_the_compare_still_counts(tmp_path):
    from fusion2solidcraft.mcp_client import McpError

    session = FakeSession()
    session.hide_error = McpError("no such command")
    report, _ = hidden_chassis_run(tmp_path, chassis_components(is_visible=False), session)
    assert report.final_check["ok"] is True
    assert report.final_check["notes"] == [
        "hidden in Fusion, not in export.step: Chassis",
        "SolidCraft could not hide these bodies: Chassis (no such command)"]


@pytest.mark.solidcraft
def test_live_hidden_body_is_left_out_of_the_compare_and_hidden_in_the_design(solidcraft_cli, tmp_path):
    """The export holds only the plate. Chassis is hidden in Fusion, so the compare leaves it out and SolidCraft hides it."""
    from fusion2solidcraft.convert import _final_compare
    from fusion2solidcraft.parity import hide_in_design as _hide_in_design

    export = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 20, "width": 10, "height": 5, "body_name": "Plate"}},
            {"command": "solid.box", "params": {"length": 3, "width": 3, "height": 3, "corner": [50, 0, 0],
                                               "body_name": "Chassis"}},
        ])
        bundle = derive_bundle(tmp_path, export=export)
        check = _final_compare(bundle, session, ["Chassis"])
        assert check["ok"] is True, check
        _hide_in_design(session, ["Chassis"], check)
        assert check["notes"] == ["hidden in Fusion, not in export.step: Chassis"]
        assert [b["name"] for b in session.measure()["bodies"]] == ["Plate", "Chassis"]
        assert session.hide_bodies(["Chassis"]) == ["Chassis"]
        assert _final_compare(bundle, session)["ok"] is False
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
