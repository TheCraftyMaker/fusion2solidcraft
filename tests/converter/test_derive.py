import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from mapper_support import against
from scfakes import FakeSession
from scshapes import Box, box_mm
from sclive import live_step
from derive_support import TRANSLATE, context, derive_bundle, derive_feature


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
