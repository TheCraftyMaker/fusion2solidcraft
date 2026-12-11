import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.picks import Unresolved
from body_ops_support import bodymap, check_properties, combine, context, mapped, one_step


@pytest.mark.parametrize("operation, op", [("Join", "join"), ("Cut", "cut"), ("Intersect", "intersect")])
def test_combine_operations(make_bundle, operation, op):
    ctx = context(make_bundle, combine(operation), bodies=bodymap("t1", "t2"))
    assert one_step(ctx, "Combine", "solid.combine") == {"name": "Combine1", "target": "Body1", "tools": ["Body2"],
                                                           "operation": op}


def test_combine_keep_tools(make_bundle):
    ctx = context(make_bundle, combine("Cut", keep=True, tools=("t2", "t3")), bodies=bodymap("t1", "t2", "t3"))
    p = one_step(ctx, "Combine", "solid.combine")
    assert p["keep_tools"] is True and p["tools"] == ["Body2", "Body3"] and p["operation"] == "cut"


def test_combine_without_keep_leaves_the_default(make_bundle):
    p = one_step(context(make_bundle, combine(), bodies=bodymap("t1", "t2")), "Combine", "solid.combine")
    assert "keep_tools" not in p


@pytest.mark.parametrize("change, reason", [
    ({"operation": "NewBody"}, "operation"),
    ({"operation": None}, "operation"),
    ({"is_keep_tool_bodies": None}, "keep"),
    ({"is_new_component": True}, "new component"),
    ({"is_new_component": None}, "new component"),
    ({"read_errors": ["operation: X"]}, "read"),
    ({"unreadable_picks": ["BRepFace"]}, "record"),
])
def test_combine_options_that_do_not_map(make_bundle, change, reason):
    feature = combine()
    feature["properties"].update(change)
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2")), "Combine")
    assert reason in err.value.reason and err.value.suggestion


def test_combine_needs_one_target_and_a_tool(make_bundle):
    feature = combine()
    feature["picks"] = feature["picks"][:1]
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2")), "Combine")


def test_combine_tool_that_is_not_in_solidcraft_is_unresolved(make_bundle):
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, combine(), bodies=bodymap("t1")), "Combine")


def test_an_integer_combine_operation_matches_the_schema_and_falls_back(make_bundle):
    rec = combine(operation=7)
    assert check_properties(rec) == []
    with pytest.raises(NotMapped, match="unknown operation value 7"):
        mapped(context(make_bundle, rec, bodies=bodymap("t1", "t2")), "Combine")
    assert check_properties(combine(operation=True)) != []
