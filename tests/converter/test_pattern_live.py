"""The pattern and mirror fixtures in a live SolidCraft, with their surfaces compared with Fusion's export.step."""
import zipfile
from typing import Callable, NamedTuple

import pytest

from face_ops_support import FIXTURES
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.shape import TOLERANCE_MM, deviation
from sclive import converted_live


def bundle_path(name):
    return str(FIXTURES / (name + ".fusion-bundle"))


def corners(body):
    return body["bbox"]["min"] + body["bbox"]["max"]


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", ["pattern", "pattern_options", "mirror"])
def test_live_copies_have_fusions_surfaces(solidcraft_cli, name):
    """Volume and area do not show a copy on the wrong side. Each body has a partner in the same place with its surfaces."""
    with converted_live(solidcraft_cli, bundle_path(name)) as (session, _):
        ours = session.measure(session.body_names())["bodies"]
        with zipfile.ZipFile(bundle_path(name)) as bundle:
            theirs = session.measure(session.insert_step(bundle.read("export.step"), 0))["bodies"]
        assert len(ours) == len(theirs)
        for body in ours:
            place = pytest.approx(corners(body), abs=TOLERANCE_MM)
            partner = next((b for b in theirs if corners(b) == place), None)
            assert partner, f"{body['name']} is where Fusion has no body"
            theirs.remove(partner)
            assert deviation(session, body["name"], partner["name"]).max_mm <= TOLERANCE_MM, body["name"]


def reverse_axis(params):
    if isinstance(params["axis"], dict):
        params["axis"] = dict(params["axis"], dir=[-x for x in params["axis"]["dir"]])


def turn_plane(params):
    if "origin" in params["plane"]:
        params["plane"] = {"origin": [10, 5, 0], "normal": [0, 1, 0]}


class WrongCopy(NamedTuple):
    """An item of a bundle whose mapped step `spoil` changes, so that the copy goes to the wrong side."""

    bundle: str
    kind: str
    item: str
    spoil: Callable[[dict], None]


@pytest.mark.solidcraft
@pytest.mark.parametrize("copy", [WrongCopy("pattern_options", "CircularPattern", "C-Pattern5", reverse_axis),
                                  WrongCopy("mirror", "Mirror", "Mirror1", turn_plane)], ids=lambda c: c.item)
def test_live_copy_of_a_hole_on_the_wrong_side_falls_back(solidcraft_cli, monkeypatch, copy):
    """The wrong copy has the volume, the area, the counts and the bounding box of Fusion's result."""
    original = MAPPERS[copy.kind]

    def mapper(ctx):
        steps = original(ctx)
        copy.spoil(steps[0]["params"])
        return steps

    monkeypatch.setitem(MAPPERS, copy.kind, mapper)
    with converted_live(solidcraft_cli, bundle_path(copy.bundle)) as (_, report):
        (found,) = [i for i in report.items if i["name"] == copy.item]
    assert found["status"] == "fallback"
    assert "surfaces deviate" in found["losses"][0].message
