import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.mappers import MAPPERS
from body_ops_support import BUNDLES, TYPES, check_properties, move, record, split


@pytest.mark.parametrize("name", ["remove", "split_body", "combine", "move", "copy_paste_body"])
def test_fixture_records_match_the_schema(name):
    """Every record of the five types in the fixture bundles validates against the definition of its type."""
    bundle = load_bundle(str(BUNDLES / (name + ".fusion-bundle")))
    found = 0
    for item in bundle.timeline:
        try:
            rec = bundle.feature(item.index)
        except KeyError:
            continue
        if rec["type"] in TYPES:
            found += 1
            assert check_properties(rec) == [], rec["name"]
    assert found


@pytest.mark.parametrize("kind, bad", [
    ("SplitBody", {}),
    ("SplitBody", {"is_splitting_tool_extended": "yes"}),
    ("Combine", {"operation": "Join", "is_keep_tool_bodies": False}),
    ("Combine", {"operation": "Glue", "is_keep_tool_bodies": False, "is_new_component": False}),
    ("Move", {}),
    ("Move", {"transform": [1, 0, 0]}),
    ("Remove", {"read_errors": "x"}),
    ("CopyPasteBody", {"unreadable_picks": [1]}),
])
def test_records_that_the_add_in_does_not_write_are_refused(kind, bad):
    assert check_properties(record(kind, [], bad)) != []


def test_records_with_null_for_a_failed_read_match_the_schema():
    assert check_properties(split([], None)) == []
    assert check_properties(record("Combine", [], {"operation": None, "is_keep_tool_bodies": None,
                                                   "is_new_component": None})) == []
    assert check_properties(move(None)) == []


def test_used_up_roles_follow_the_pick_fields():
    """Remove uses up its item and Combine its tools. The other three types change bodies that their result lists."""
    from fusion2solidcraft.fallback import USED_UP_ROLES
    from fusion_bundle_export.export_features import PICK_FIELDS

    assert USED_UP_ROLES["Remove"] == "item" and USED_UP_ROLES["Combine"] == "tools"
    for kind in ("Remove", "Combine"):
        assert USED_UP_ROLES[kind] in [role for _, role in PICK_FIELDS[kind]]
    assert not {"SplitBody", "Move", "CopyPasteBody"} & set(USED_UP_ROLES)


def test_registered_by_timeline_type():
    from fusion2solidcraft.mappers import mapper_for

    assert mapper_for("RemoveFeature") is MAPPERS["Remove"]
    assert mapper_for("adsk::fusion::SplitBodyFeature") is MAPPERS["SplitBody"]
    assert mapper_for("CombineFeature") is MAPPERS["Combine"]
    assert mapper_for("MoveFeature") is MAPPERS["Move"]
    assert mapper_for("CopyPasteBodyFeature") is MAPPERS["CopyPasteBody"]
