import copy

import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, FeatureContext
from fusion2solidcraft.fallback import FallbackError, apply_fallback
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.report import FEATURE_NOT_SUPPORTED, Loss
from fusion2solidcraft.session import ImportRefused
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm
from scbundles import extrude_feature, profile_pick, rect_sketch, timeline_item

# As the add-in writes a Combine: PICK_FIELDS roles "target" and "tools", snake_case properties.
COMBINE = {"index": 4, "name": "Combine1", "type": "Combine",
           "properties": {"operation": "Join", "is_keep_tool_bodies": False, "is_new_component": False}, "picks": [
    {"kind": "body", "role": "target", "token": "ta", "name": "A", "component": "Body"},
    {"kind": "body", "role": "tools", "token": "tb", "name": "B", "component": "Body"},
]}


def setup(make_bundle, feature=COMBINE, result=None, step=b"STEP-4", components=None, later=(), later_sketch=None,
          later_results=None):
    """`later` lists features after item 4, `later_sketch` a sketch after it, `later_results` the results of later
    items, and `components` the final components.json bodies."""
    timeline = [timeline_item(4, feature["name"], feature["type"])]
    timeline += [timeline_item(f["index"], f["name"], f["type"]) for f in later]
    sketches = {}
    if later_sketch is not None:
        timeline.append(timeline_item(later_sketch["index"], later_sketch["name"], "Sketch"))
        sketches[later_sketch["index"]] = later_sketch
    features = {**{f["index"]: f for f in later}, 4: feature}
    result = result if result is not None else [box_cm("ta", "A", Box(0, 0, 0, 30, 10, 5))]
    path = make_bundle(timeline, features=features, sketches=sketches, results={**(later_results or {}), 4: result},
                       steps={4: step} if step else {}, components=components)
    session = FakeSession({"A": box_mm(Box(0, 0, 0, 20, 10, 5)), "B": box_mm(Box(20, 0, 0, 30, 10, 5)),
                           "Other": box_mm(Box(50, 0, 0, 51, 1, 1))})
    session.step_bodies = {b"STEP-4": [box_mm(Box(0, 0, 0, 30, 10, 5))]}
    bodies = BodyMap()
    bodies.bind("ta", "A")
    bodies.bind("tb", "B")
    bodies.bind("to", "Other")
    bundle = load_bundle(path)
    ctx = FeatureContext(bundle=bundle, index=4, feature=bundle.feature(4), bodies=bodies, params=ParamMap([]),
                         session=session)
    session.checkpoint("item-4")
    bodies.checkpoint("item-4")
    return ctx, session, bodies


def loss():
    return Loss(FEATURE_NOT_SUPPORTED, 4, "no mapping for Combine", "solid.combine")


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


# A join extrude into A with B as a second participant, as Extrude57 (226) of the police station design: Fusion merges
# B into A, so the result lists only A and B is gone after the feature.
JOIN = extrude_feature(4, "Extrude57", "Join", picks=[
    profile_pick(),
    {"kind": "body", "role": "participant", "token": "ta", "name": "A", "component": "Body"},
    {"kind": "body", "role": "participant", "token": "tb", "name": "B", "component": "Body"},
])


def final_bodies(*pairs):
    return [{"id": "c1", "name": "Body", "bodies": [{"token": t, "name": n} for t, n in pairs]}]


def test_fallback_removes_a_join_participant_that_fusion_merged(make_bundle):
    ctx, session, bodies = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")))
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.calls("remove_bodies")[0][1]) == ["A", "B"]
    assert sorted(session.bodies) == ["A", "Other"]
    assert not bodies.has("tb")
    assert ctx.losses[-1].message == (
        "no mapping for Combine; removed because Fusion no longer has them after this item: B (token tb)")


def test_fallback_finds_a_tokenless_pick_by_name_and_removes_it_when_gone(make_bundle):
    """A pick without a token, as for a derived body: the map finds the body by component and name, and its token
    (a Fusion token, the derive binds the recorded ones) decides whether Fusion still has it."""
    feature = copy.deepcopy(JOIN)
    del feature["picks"][2]["token"]
    ctx, session, bodies = setup(make_bundle, feature, components=final_bodies(("ta", "A"), ("to", "Other")))
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "Other"]
    assert "B (token tb)" in ctx.losses[-1].message


def test_fallback_message_is_unchanged_when_no_body_is_gone(make_bundle):
    ctx, _, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("tb", "B"), ("to", "Other")))
    apply_fallback(ctx, "item-4", loss())
    assert ctx.losses == [loss()]


def test_fallback_keeps_a_join_participant_that_a_later_face_pick_names(make_bundle):
    fillet = {"index": 5, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": [
        {"kind": "edge", "role": "edges", "body_token": "tb", "point_cm": [2.5, 0.0, 0.5], "curve": "Line",
         "length_cm": 1.0}]}
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")), later=[fillet])
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_keeps_a_join_participant_that_a_later_sketch_projects(make_bundle):
    sketch = rect_sketch(5, "Sketch9")
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [2.5, 0.0, 0.5], "body": "tb"}
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")),
                            later_sketch=sketch)
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_keeps_a_join_participant_that_a_later_result_names(make_bundle):
    move = {"index": 5, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": []}
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")), later=[move],
                            later_results={5: [box_cm("tb", "B", Box(20, 0, 0, 30, 10, 5))]})
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_keeps_a_join_participant_that_fusion_still_has(make_bundle):
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("tb", "B"), ("to", "Other")))
    apply_fallback(ctx, "item-4", loss())
    assert session.calls("remove_bodies")[0][1] == ["A"]
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_keeps_a_join_participant_that_a_later_item_picks(make_bundle):
    remove = {"index": 5, "name": "RemoveBody-B", "type": "Remove", "properties": {},
              "picks": [{"kind": "body", "role": "item", "token": "tb", "name": "B", "component": "Body"}]}
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")), later=[remove])
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_used_up_roles_are_the_add_in_pick_roles():
    """The roles that fallback treats as used up are the roles the add-in writes for those feature types."""
    from fusion_bundle_export.export_features import PICK_FIELDS
    from fusion2solidcraft.fallback import USED_UP_ROLES

    for kind, role in USED_UP_ROLES.items():
        assert role in [r for _, r in PICK_FIELDS[kind]], kind
