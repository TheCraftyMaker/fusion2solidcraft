"""Lofts in a live SolidCraft session: the converted bodies have the surfaces of Fusion's."""
import pytest

from face_ops_support import FIXTURES
from sclive import assert_fusions_shape, converted_live

NATIVE = {"loft": ["Loft%d" % n for n in (1, 2, 3, 4, 5, 7)], "loft_guides": ["Loft3"]}


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", sorted(NATIVE))
def test_live_loft_matches_fusions_shape(solidcraft_cli, name):
    path = str(FIXTURES / (name + ".fusion-bundle"))
    with converted_live(solidcraft_cli, path) as (session, report):
        converted = {i["name"] for i in report.items if i["status"] == "converted"}
        assert set(NATIVE[name]) <= converted, report.items
        assert_fusions_shape(session, path)
