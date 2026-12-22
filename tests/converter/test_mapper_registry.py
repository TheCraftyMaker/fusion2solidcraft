"""The mapper registry finds each module of the mappers package that has register(mappers)."""

import sys

import pytest

from fusion2solidcraft import mappers
from fusion2solidcraft.mappers import MAPPERS, build


def test_registry_holds_every_mapper_type():
    assert set(MAPPERS) >= set([
        "Chamfer", "Combine", "ConstructionAxis", "ConstructionPlane", "ConstructionPoint", "CopyPasteBody", "DeleteFace",
        "Derive", "Emboss", "Extrude", "Fillet", "Move", "Occurrence", "OffsetFaces", "Remove", "Revolve", "Shell", "SplitBody",
        "CircularPattern", "Mirror", "PathPattern", "RectangularPattern",
    ])


def make_package(tmp_path, name, modules):
    package = tmp_path / name
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    for module, source in modules.items():
        (package / (module + ".py")).write_text(source, encoding="utf-8")
    return package


@pytest.fixture
def importable(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    yield tmp_path
    for name in [n for n in sys.modules if n.startswith("fake_mappers")]:
        del sys.modules[name]


def test_a_new_module_is_found_without_other_changes(importable):
    package = make_package(importable, "fake_mappers_new", {
        "revolve": "def register(mappers):\n    mappers['Revolve'] = 'revolve'\n",
        "helpers": "VALUE = 1\n",
    })
    assert build([str(package)], "fake_mappers_new") == {"Revolve": "revolve"}


def test_a_type_registered_twice_is_refused(importable):
    package = make_package(importable, "fake_mappers_twice", {
        "first": "def register(mappers):\n    mappers['Hole'] = 1\n",
        "second": "def register(mappers):\n    mappers['Hole'] = 2\n",
    })
    with pytest.raises(ValueError, match="Hole"):
        build([str(package)], "fake_mappers_twice")


def test_the_package_has_no_hard_coded_module_list():
    source = open(mappers.__file__, encoding="utf-8").read()
    assert "body_ops" not in source and "split_body" not in source
