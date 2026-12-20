import copy
import json
import zipfile
from pathlib import Path

import pytest

from fusion2solidcraft.bundle import _load_schema, validate
from derive_support import derive_feature

SCHEMA = _load_schema("feature")
BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"

# The type strings of export_features.py: the Fusion class name without the Feature suffix.
PINNED = [
    "Extrude", "Fillet", "Shell", "OffsetFaces", "DeleteFace", "SplitBody", "Combine", "Move", "Remove",
    "CopyPasteBody", "Emboss", "Derive", "Occurrence", "ConstructionPlane",
]


def _records():
    for path in sorted(BUNDLES.glob("*.fusion-bundle")):
        with zipfile.ZipFile(path) as z:
            for name in sorted(z.namelist()):
                parts = name.split("/")
                if len(parts) == 4 and parts[0] == "designs" and parts[2] == "features" and name.endswith(".json"):
                    yield path.name, name, json.loads(z.read(name))


# Fusion derives only from a saved design, so no fixture bundle has a Derive item.
RECORDS = list(_records()) + [("test_derive", "designs/d/features/0.json", derive_feature())]


def _first(kind):
    for _, _, record in RECORDS:
        if record["type"] == kind:
            return record
    pytest.fail("no fixture record of type %s" % kind)


def _definition(kind):
    for branch in SCHEMA["anyOf"]:
        if branch.get("properties", {}).get("type") == {"enum": [kind]}:
            return SCHEMA["definitions"][branch["properties"]["properties"]["$ref"].split("/")[-1]]
    pytest.fail("no branch for %s" % kind)


def test_fixtures_exist():
    assert {r["type"] for _, _, r in RECORDS} >= set(PINNED)


@pytest.mark.parametrize("bundle,member,record", RECORDS, ids=["%s:%s" % (b, m.rsplit("/", 1)[-1]) for b, m, _ in RECORDS])
def test_fixture_record_matches_full_schema(bundle, member, record):
    assert validate(record, SCHEMA) == []


@pytest.mark.parametrize("kind", PINNED)
def test_pinned_type_has_a_branch(kind):
    assert _definition(kind) is not None


@pytest.mark.parametrize("kind", PINNED)
def test_pinned_type_enforces_its_definition(kind):
    record = copy.deepcopy(_first(kind))
    required = _definition(kind).get("required")
    if required:
        for key in required:
            broken = copy.deepcopy(record)
            broken["properties"].pop(key, None)
            assert validate(broken, SCHEMA), "%s record without %s passed" % (kind, key)
    elif "read_errors" in _definition(kind).get("properties", {}):
        record["properties"]["read_errors"] = "not a list"
        assert validate(record, SCHEMA)
    else:
        pytest.skip("%s pins no property that a record could break" % kind)


def test_unpinned_type_passes_through():
    record = {"index": 1, "name": "X", "type": "Loft", "properties": {"anything": 1}, "picks": []}
    assert validate(record, SCHEMA) == []


def test_schema_files_are_valid_json_with_lines_under_140_characters():
    """The wrapped $comment keys are ignored by validate, which reads only the keywords that it knows."""
    import json
    from pathlib import Path

    import fusion2solidcraft

    for path in sorted((Path(fusion2solidcraft.__file__).parent / "schema").rglob("*.json")):
        text = path.read_text(encoding="utf-8")
        json.loads(text)
        assert max(len(line) for line in text.splitlines()) < 140, path.name
    schema = _load_schema("components")
    assert "$comment2" in schema
    assert validate({"components": [], "occurrences": []}, schema) == []
