import pytest

from fusion2solidcraft.context import NotMapped
from scshapes import Box, box_cm
from body_ops_support import body_pick, bodymap, context, mapped, one_step, record


def test_copy_paste_body_makes_a_copy_named_as_in_fusion(make_bundle):
    bodies = bodymap("t1")
    feature = record("CopyPasteBody", [body_pick("t1", "Body1", "source")], name="CopyPasteBodies1")
    ctx = context(make_bundle, feature, [box_cm("t2", "Body2", Box(0, 0, 0, 20, 10, 10))], bodies=bodies)
    assert one_step(ctx, "CopyPasteBody", "solid.move") == {
        "name": "CopyPasteBodies1", "bodies": ["Body1"], "copy": True, "body_names": ["Body2"]}
    assert bodies.sc_name("t2") == "Body2"


def test_copy_paste_body_name_taken_gets_a_suffix(make_bundle):
    bodies = bodymap("t1")
    bodies.bind("t9", "Body2", "Other")
    feature = record("CopyPasteBody", [body_pick("t1", "Body1", "source")])
    ctx = context(make_bundle, feature, [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1))], bodies=bodies)
    assert one_step(ctx, "CopyPasteBody", "solid.move")["body_names"] == ["Body2 (2)"]


def test_copy_paste_body_result_count_must_match(make_bundle):
    feature = record("CopyPasteBody", [body_pick("t1", "Body1", "source")])
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, [], bodies=bodymap("t1")), "CopyPasteBody")


def test_copy_paste_body_without_source_does_not_map(make_bundle):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, record("CopyPasteBody", []), []), "CopyPasteBody")
