import zipfile

import pytest

from face_ops_support import FIXTURES
from fusion2solidcraft.shape import TOLERANCE_MM, deviation
from sclive import converted_live


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", ["chamfer", "chamfer_two_distances", "chamfer_angle", "chamfer_sets",
                                  "chamfer_orientation"])
def test_live_chamfer_matches_fusions_shape(solidcraft_cli, name):
    """Volume and area do not show a swapped orientation, so the surfaces are compared with export.step."""
    path = str(FIXTURES / (name + ".fusion-bundle"))
    with converted_live(solidcraft_cli, path) as (session, report):
        assert all(i["status"] != "fallback" for i in report.items), report.items
        (body,) = session.body_names()
        with zipfile.ZipFile(path) as bundle:
            (fusion,) = session.insert_step(bundle.read("export.step"), 0)
        assert deviation(session, body, fusion).max_mm <= TOLERANCE_MM
