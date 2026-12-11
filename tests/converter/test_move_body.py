import pytest

from fusion2solidcraft.context import NotMapped
from body_ops_support import body_pick, bodymap, context, mapped, move, one_step


def translation(x, y, z):
    return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1]


def test_move_translation_is_in_mm(make_bundle):
    p = one_step(context(make_bundle, move(translation(3.0, -0.5, 0.25)), bodies=bodymap("t1")), "Move", "solid.move")
    assert p == {"name": "Move1", "bodies": ["Body1"], "translate": [30.0, -5.0, 2.5]}


def test_move_with_a_rotation_gives_the_matrix(make_bundle):
    """A quarter turn about Z with the translation (0.5, 0, 0) cm."""
    m = [0, -1, 0, 0.5, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    p = one_step(context(make_bundle, move(m), bodies=bodymap("t1")), "Move", "solid.move")
    assert p["matrix"] == [0, -1, 0, 5.0, 1, 0, 0, 0.0, 0, 0, 1, 0.0, 0, 0, 0, 1] and "translate" not in p


def test_move_of_several_bodies(make_bundle):
    picks = [body_pick("t2", "Body2", "inputs"), body_pick("t1", "Body1", "inputs")]
    p = one_step(context(make_bundle, move(translation(1, 0, 0), picks), bodies=bodymap("t1", "t2")), "Move",
                 "solid.move")
    assert p["bodies"] == ["Body2", "Body1"]


@pytest.mark.parametrize("feature, reason", [
    (move(None), "transform"),
    (move(translation(1, 0, 0), [{"kind": "face", "role": "inputs", "body_token": "t1", "point_cm": [0, 0, 0]}]),
     "bodies"),
    (move(translation(1, 0, 0), []), "bodies"),
])
def test_move_that_does_not_map(make_bundle, feature, reason):
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1")), "Move")
    assert reason in err.value.reason


def test_move_with_unreadable_inputs_does_not_map(make_bundle):
    feature = move(translation(1, 0, 0))
    feature["properties"]["unreadable_picks"] = ["Component"]
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, bodies=bodymap("t1")), "Move")
