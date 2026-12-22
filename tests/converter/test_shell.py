import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import steps_of
from face_ops_support import BODY_TOKEN, USER, context, distance_param, expr, shell_feature


def test_shell_opens_the_picked_faces(make_bundle):
    ctx = context(make_bundle, shell_feature(), [distance_param("innerThickness", "wall")] + USER)
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert p == {"name": "Shell1", "body": "Body1", "faces": [[10.0, 5.0, 10.0]], "thickness": "wall",
                 "direction": "inside", "tangent_chain": False}


def test_shell_outside_thickness_grows_outwards(make_bundle):
    ctx = context(make_bundle, shell_feature(inside=None, outside=expr("1.5 mm", 0.15)))
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert (p["direction"], p["thickness"]) == ("outside", "1.5 mm")


def test_shell_zero_inside_and_outside_thickness_counts_as_none(make_bundle):
    ctx = context(make_bundle, shell_feature(inside=expr("0 mm", 0.0), outside=expr("1.5 mm", 0.15)))
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert p["direction"] == "outside"


def test_shell_of_a_body_has_no_open_face(make_bundle):
    body = {"kind": "body", "token": BODY_TOKEN, "name": "Body1", "component": "Body", "role": "inputs"}
    ctx = context(make_bundle, shell_feature(picks=()))
    ctx.feature["picks"] = [body]
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert p["faces"] == [] and p["body"] == "Body1"


def test_shell_with_equal_inside_and_outside_thickness_is_a_two_sided_shell(make_bundle):
    """SolidCraft's `both` takes the whole wall and puts half on each side, so the equal parts add up."""
    ctx = context(make_bundle, shell_feature(inside=expr("wall", 0.2), outside=expr("2 mm", 0.2)),
                  [distance_param("innerThickness", "wall"), distance_param("outerThickness", "2 mm")] + USER)
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert (p["direction"], p["thickness"]) == ("both", "(wall) + (2 mm)")


def test_shell_outside_thickness_uses_its_parameter(make_bundle):
    ctx = context(make_bundle, shell_feature(inside=None, outside=expr("wall", 0.2)),
                  [distance_param("outerThickness", "wall")] + USER)
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert (p["direction"], p["thickness"]) == ("outside", "wall")


@pytest.mark.parametrize("record, reason", [
    (shell_feature(outside=expr("1 mm", 0.1)), "unequal"),
    (shell_feature(shell_type="Rounded"), "rounded"),
    (shell_feature(inside=None), "thickness"),
    (shell_feature(inside=expr("0 mm", 0.0)), "thickness"),
    (shell_feature(shell_type=None), "shell type"),
    (shell_feature(read_errors=["outsideThickness: RuntimeError"]), "outside"),
    (shell_feature(unreadable_picks=["BRepFace"]), "read"),
    (shell_feature(picks=()), "input"),
])
def test_shell_options_without_a_mapping_are_not_mapped(make_bundle, record, reason):
    with pytest.raises(NotMapped, match="(?i)" + reason):
        MAPPERS["Shell"](context(make_bundle, record))
