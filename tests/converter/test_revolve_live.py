import zipfile

import pytest

from face_ops_support import FIXTURES
from fusion2solidcraft.shape import TOLERANCE_MM, deviation
from sclive import converted_live

# The revolves that convert natively. Revolve11 turns to a face behind it: Fusion turns to the plane of the face and
# SolidCraft turns until the face itself, so that item falls back.
NATIVE = {"revolve": ["Revolve%d" % n for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12)], "revolve_surface": ["Revolve1"]}


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", sorted(NATIVE))
def test_live_revolve_matches_fusions_shape(solidcraft_cli, name):
    """Volume and area do not show a mirrored or wrongly turned result, so the surfaces are compared with export.step."""
    path = str(FIXTURES / (name + ".fusion-bundle"))
    with converted_live(solidcraft_cli, path) as (session, report):
        converted = {i["name"] for i in report.items if i["status"] == "converted"}
        assert set(NATIVE[name]) <= converted, report.items
        mine = list(session.body_names())
        with zipfile.ZipFile(path) as bundle:
            fusion = session.insert_step(bundle.read("export.step"), 0)
        assert len(mine) == len(fusion)
        for body in mine:
            # The body of the same name matches almost always, and comparing every pair takes minutes.
            namesake_first = sorted(fusion, key=lambda other: other != body + " (2)")
            assert any(deviation(session, body, other).max_mm <= TOLERANCE_MM for other in namesake_first), body
