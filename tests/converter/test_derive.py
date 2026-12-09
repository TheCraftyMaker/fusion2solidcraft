import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.report import Report
from fusion2solidcraft.session import open_session
from lib.zipwriter import BundleWriter
from scfakes import FIELDS, FakeSession, box_cm, box_mm, live_step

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


def derive_bundle(tmp_path, step=b"STEP-CHASSIS", feature=None, export=b"STEP-ALL"):
    """A bundle with one Derive item at index 0, made with the add-in's BundleWriter. Fusion derives only from a saved
    design, so no fixture bundle has one."""
    writer = BundleWriter(str(tmp_path / "derive.fusion-bundle"))
    item = {"index": 0, "name": "Derived from Chassis v26", "type": "Derive", "health": "ok", "health_message": "",
            "suppressed": False, "group": None}
    writer.add_json("designs/d1/timeline.json", {"items": [item]})
    writer.add_json("designs/d1/features/0.json", feature or derive_feature())
    writer.add_json("designs/d1/parameters.json", {"parameters": []})
    writer.add_json("designs/d1/components.json", {"components": [{"id": "c1", "name": "Body"}], "occurrences": []})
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
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(0, 0, 0, 20, 10, 10)]
    ctx = context(derive_bundle(tmp_path, feature=derive_feature(transform=TRANSLATE)), session)
    steps = MAPPERS["Derive"](ctx)
    assert session.calls("import_step") == [("import_step", b"STEP-CHASSIS", ["Chassis"])]
    assert steps == [{"command": "solid.move", "params": {"bodies": ["Chassis"], "name": "Derived from Chassis v26",
                                                          "matrix": [1, 0, 0, 50.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]}}]
    assert [loss.code for loss in ctx.losses] == ["fusion/derive.base-body"]
    assert ctx.bodies.sc_name("tk") == "Chassis" and ctx.bodies.find("Body", "Chassis") == "tk"


def test_derive_without_transform_is_the_identity(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(0, 0, 0, 20, 10, 10)]
    assert MAPPERS["Derive"](context(derive_bundle(tmp_path), session)) == []


def test_derive_with_a_different_body_count_does_not_map(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(0, 0, 0, 1, 1, 1), box_mm(0, 0, 0, 1, 1, 1)]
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
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(0, 0, 0, 20, 10, 10)]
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
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(0, 0, 0, 1, 1, 1), box_mm(0, 0, 0, 1, 1, 1)]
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
