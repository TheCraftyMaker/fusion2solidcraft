"""The feature registry: one module per feature type in fusion_bundle_export/features/."""
import importlib
import pkgutil

import pytest

from fusion_bundle_export import export_features, features, feature_properties
from fusion_bundle_export.feature_reading import Reader

# The pick fields as export_features.py listed them before the registry existed.
EXPECTED_PICK_FIELDS = {
    "Extrude": [("profile", "profile"), ("participantBodies", "participant"), ("extentOne.entity", "to"),
                ("extentTwo.entity", "to2"), ("startExtent.entity", "from")],
    "SplitBody": [("splitBodies", "bodies"), ("splittingTool", "tool")],
    "Remove": [("itemToRemove", "item")],
    "Combine": [("targetBody", "target"), ("toolBodies", "tools")],
    "Fillet": [("edgeSets", "edges")],
    "Chamfer": [("edgeSets", "edges")],
    "Shell": [("inputEntities", "inputs")],
    "DeleteFace": [("deletedFaces", "faces")],
    "Move": [("inputEntities", "inputs")],
    "OffsetFaces": [("inputFaces", "faces")],
    "Emboss": [("inputFaces", "faces"), ("profiles", "profiles")],
    "CopyPasteBody": [("sourceBody", "source")],
    "RectangularPattern": [("inputEntities", "inputs"), ("directionOneEntity", "direction_one"),
                           ("directionTwoEntity", "direction_two")],
    "CircularPattern": [("inputEntities", "inputs"), ("axis", "axis")],
    "PathPattern": [("inputEntities", "inputs")],
    "Mirror": [("inputEntities", "inputs"), ("mirrorPlane", "plane")],
}
EXPECTED_READERS = {"Extrude", "Fillet", "Chamfer", "Shell", "Emboss", "SplitBody", "Combine", "OffsetFaces", "Move",
                    "RectangularPattern", "CircularPattern", "PathPattern", "Mirror"}


def test_registry_builds_the_pick_fields_of_every_type():
    # Types that later tasks add are not listed here, so each task changes its own tests only.
    assert {k: v for k, v in export_features.PICK_FIELDS.items() if k in EXPECTED_PICK_FIELDS} == EXPECTED_PICK_FIELDS


def test_registry_builds_a_reader_for_each_type_that_has_one():
    assert EXPECTED_READERS <= set(feature_properties.PROPERTIES)


def test_each_feature_module_has_register():
    names = [m.name for m in pkgutil.iter_modules(features.__path__) if not m.name.startswith("_")]
    assert names
    for name in names:
        assert callable(importlib.import_module("fusion_bundle_export.features." + name).register), name


def test_a_type_is_added_by_registering_it_and_without_editing_shared_files():
    readers = features.Readers()

    def register(r):
        r.add("Revolve", read=lambda rd, f: {"angle": rd.get(f, "angle")}, picks=[("profile", "profile")])

    register(readers)
    assert set(readers.properties) == {"Revolve"}
    assert readers.pick_fields == {"Revolve": [("profile", "profile")]}


def test_a_picks_only_type_has_no_reader():
    readers = features.Readers()
    readers.add("Remove", picks=[("itemToRemove", "item")])
    assert readers.properties == {}


def test_a_type_registered_twice_is_refused():
    readers = features.Readers()
    readers.add("Shell", read=lambda r, f: {})
    with pytest.raises(ValueError):
        readers.add("Shell", read=lambda r, f: {})


def test_read_properties_of_an_unregistered_type_is_empty():
    assert feature_properties.read_properties(Reader(), "Hologram", object()) == {}
