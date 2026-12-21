"""schema/feature.schema.json is the base of the feature schema. Each type adds schema/features/<type>.schema.json."""
import json
from pathlib import Path

import fusion2solidcraft
from fusion2solidcraft.bundle import validate
from fusion2solidcraft.json_schema import join_feature_schema, load_schema

SCHEMA_DIR = Path(fusion2solidcraft.__file__).parent / "schema"
TYPES = [
    "Extrude", "Fillet", "Shell", "OffsetFaces", "DeleteFace", "SplitBody", "Combine", "Move", "Remove",
    "CopyPasteBody", "Emboss", "Derive", "Occurrence", "ConstructionPlane", "ConstructionAxis", "ConstructionPoint",
    "RectangularPattern", "CircularPattern", "PathPattern", "Mirror",
]
BASE = {
    "type": "object",
    "required": ["type"],
    "properties": {"type": {"type": "string"}, "properties": {"type": "object"}},
    "definitions": {"expression": {"type": "object"}},
}
PART = {
    "feature_type": "Revolve",
    "properties": {"type": "object", "required": ["angle"], "properties": {"angle": {"$ref": "#/definitions/expression"}}},
    "definitions": {"axis_pick": {"type": "string"}},
}


def test_each_pinned_type_has_a_schema_file():
    files = {p.name for p in (SCHEMA_DIR / "features").glob("*.schema.json")}
    assert len(files) == len(TYPES)
    parts = [json.loads((SCHEMA_DIR / "features" / n).read_text(encoding="utf-8")) for n in files]
    assert sorted(p["feature_type"] for p in parts) == sorted(TYPES)


def test_the_base_schema_pins_no_type():
    base = json.loads((SCHEMA_DIR / "feature.schema.json").read_text(encoding="utf-8"))
    assert "anyOf" not in base
    assert not [k for k in base["definitions"] if k.endswith("_properties")]


def test_the_joined_schema_has_one_branch_for_each_type_and_a_pass_through():
    joined = load_schema("feature")
    first, *branches = joined["anyOf"]
    assert sorted(first["properties"]["type"]["not"]["enum"]) == sorted(TYPES)
    assert sorted(b["properties"]["type"]["enum"][0] for b in branches) == sorted(TYPES)
    for branch in branches:
        assert branch["properties"]["properties"]["$ref"].split("/")[-1] in joined["definitions"]


def test_a_part_adds_a_branch_and_its_definitions_to_the_base():
    joined = join_feature_schema(BASE, [PART])
    assert joined["definitions"]["revolve_properties"] == PART["properties"]
    assert joined["definitions"]["axis_pick"] == {"type": "string"}
    assert "anyOf" in joined and "anyOf" not in BASE


def test_a_joined_part_is_enforced():
    joined = join_feature_schema(BASE, [PART])
    good = {"type": "Revolve", "properties": {"angle": {}}}
    assert validate(good, joined) == []
    assert validate({"type": "Revolve", "properties": {}}, joined)
    assert validate({"type": "Loft", "properties": {}}, joined) == []


def test_load_schema_of_another_name_reads_its_own_file():
    assert load_schema("sketch") == json.loads((SCHEMA_DIR / "sketch.schema.json").read_text(encoding="utf-8"))
