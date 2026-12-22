import pytest

from face_ops_support import FIXTURES
from sclive import assert_fusions_shape, converted_live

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
        assert_fusions_shape(session, path)
