import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.picks import Unresolved
from body_ops_support import body_pick, bodymap, context, mapped, one_step, record


def test_remove_maps_to_solid_remove_and_forgets_the_body(make_bundle):
    bodies = bodymap("t1", "t2")
    ctx = context(make_bundle, record("Remove", [body_pick("t2", "Body2", "item")], name="RemoveBody-Body2"),
                  bodies=bodies)
    assert one_step(ctx, "Remove", "solid.remove") == {"name": "RemoveBody-Body2", "bodies": ["Body2"]}
    assert not bodies.has("t2") and bodies.has("t1")


def test_remove_of_a_body_that_is_not_in_solidcraft_is_unresolved(make_bundle):
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, record("Remove", [body_pick("gone", "Ghost", "item")]), bodies=bodymap("t1")),
               "Remove")


@pytest.mark.parametrize("props", [{"unreadable_picks": ["ConstructionPlane"]}, {"read_errors": ["picks item: X"]}])
def test_remove_with_an_incomplete_record_does_not_map(make_bundle, props):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, record("Remove", [body_pick("t1", "Body1", "item")], props), bodies=bodymap("t1")),
               "Remove")


def test_remove_without_a_body_does_not_map(make_bundle):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, record("Remove", [])), "Remove")
