import copy

from fusion2solidcraft.fallback import apply_fallback
from scshapes import Box, box_cm
from scbundles import extrude_feature, profile_pick, rect_sketch
from fallback_support import Later, loss, setup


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
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")), later=Later([fillet]))
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_keeps_a_join_participant_that_a_later_sketch_projects(make_bundle):
    sketch = rect_sketch(5, "Sketch9")
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [2.5, 0.0, 0.5], "body": "tb"}
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")),
                            later=Later(sketch=sketch))
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]


def test_fallback_keeps_a_join_participant_that_a_later_result_names(make_bundle):
    move = {"index": 5, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": []}
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")), 
                            later=Later([move], results={5: [box_cm("tb", "B", Box(20, 0, 0, 30, 10, 5))]}))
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
    ctx, session, _ = setup(make_bundle, JOIN, components=final_bodies(("ta", "A"), ("to", "Other")), later=Later([remove]))
    apply_fallback(ctx, "item-4", loss())
    assert sorted(session.bodies) == ["A", "B", "Other"]
