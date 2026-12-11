import pytest

from fusion2solidcraft.fallback import FallbackError, apply_fallback
from fusion2solidcraft.report import FEATURE_NOT_SUPPORTED
from fusion2solidcraft.session import ImportRefused
from scshapes import Box, box_mm
from fallback_support import COMBINE, loss, setup


def test_fallback_removes_then_imports_and_binds(make_bundle):
    ctx, session, bodies = setup(make_bundle)
    bodies.bind("tnew", "Scratch")
    session.bodies["Scratch"] = box_mm(Box(0, 0, 0, 1, 1, 1))
    apply_fallback(ctx, "item-4", loss())
    kinds = [c[0] for c in session.log]
    assert kinds.index("restore") < kinds.index("remove_bodies") < kinds.index("import_step")
    assert sorted(session.calls("remove_bodies")[0][1]) == ["A", "B"]
    assert session.calls("import_step")[0][1:] == (b"STEP-4", ["A"])
    assert sorted(session.bodies) == ["A", "Other"]
    assert session.bodies["A"]["volume_mm3"] == 1500
    assert bodies.sc_name("ta") == "A"
    assert not bodies.has("tb") and not bodies.has("tnew")
    assert bodies.sc_name("to") == "Other"
    assert ctx.losses == [loss()]


def test_fallback_binds_the_name_that_the_import_gave(make_bundle):
    ctx, session, bodies = setup(make_bundle)
    session.held_names = {"A"}
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A (2)", "Other"]
    assert bodies.sc_name("ta") == "A (2)"
    assert any("'A'" in w and "'A (2)'" in w for w in ctx.warnings)


def test_fallback_goes_on_when_solidcraft_refuses_the_import(make_bundle):
    ctx, session, bodies = setup(make_bundle)
    session.import_error = ImportRefused("step 1: no")
    apply_fallback(ctx, "item-4", loss())
    assert not bodies.has("ta")
    assert "SolidCraft refused the import" in ctx.losses[-1].message
    assert "removed" in ctx.losses[-1].message and "A (token ta)" in ctx.losses[-1].message
    assert ctx.losses[-1].code == FEATURE_NOT_SUPPORTED
    assert any("refused the import" in w for w in ctx.warnings)


def test_fallback_keeps_tool_bodies_when_fusion_keeps_them(make_bundle):
    feature = dict(COMBINE, properties=dict(COMBINE["properties"], is_keep_tool_bodies=True))
    ctx, session, bodies = setup(make_bundle, feature)
    apply_fallback(ctx, "item-4", loss())
    assert session.calls("remove_bodies")[0][1] == ["A"]
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_without_result_bodies_only_removes(make_bundle):
    feature = {"index": 4, "name": "Remove1", "type": "Remove", "properties": {},
               "picks": [{"kind": "body", "role": "item", "token": "tb", "name": "B", "component": "Body"}]}
    ctx, session, bodies = setup(make_bundle, feature, result=[], step=None)
    apply_fallback(ctx, "item-4", loss())
    assert session.calls("import_step") == []
    assert sorted(session.bodies) == ["A", "Other"]


def test_fallback_without_step_data_is_an_error(make_bundle):
    ctx, _, _ = setup(make_bundle, step=None)
    with pytest.raises(FallbackError):
        apply_fallback(ctx, "item-4", loss())


def test_fallback_keeps_bodies_that_the_result_does_not_list(make_bundle):
    """A split of A by a face of B (kept by Fusion) and a body tool C (kept too): only A is replaced."""
    feature = {"index": 4, "name": "Split1", "type": "SplitBody",
               "properties": {"is_splitting_tool_extended": False}, "picks": [
        {"kind": "body", "role": "target", "token": "ta", "name": "A", "component": "Body"},
        {"kind": "face", "role": "tool", "body_token": "tb", "point_cm": [2.0, 0.5, 0.25], "surface": "Plane",
         "area_cm2": 0.5},
        {"kind": "body", "role": "tool", "token": "to", "name": "Other", "component": "Body"},
    ]}
    ctx, session, bodies = setup(make_bundle, feature)
    apply_fallback(ctx, "item-4", loss())
    assert session.calls("remove_bodies")[0][1] == ["A"]
    assert sorted(session.bodies) == ["A", "B", "Other"]
    assert bodies.sc_name("tb") == "B" and bodies.sc_name("to") == "Other"


def test_fallback_removes_a_remove_target_absent_from_the_result(make_bundle):
    feature = {"index": 4, "name": "Remove1", "type": "Remove", "properties": {},
               "picks": [{"kind": "body", "role": "item", "token": "to", "name": "Other", "component": "Body"}]}
    ctx, session, _ = setup(make_bundle, feature, result=[], step=None)
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B"]


def test_used_up_roles_are_the_add_in_pick_roles():
    """The roles that fallback treats as used up are the roles the add-in writes for those feature types."""
    from fusion_bundle_export.export_features import PICK_FIELDS
    from fusion2solidcraft.fallback import USED_UP_ROLES

    for kind, role in USED_UP_ROLES.items():
        assert role in [r for _, r in PICK_FIELDS[kind]], kind
