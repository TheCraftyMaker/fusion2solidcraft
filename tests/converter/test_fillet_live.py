import zipfile

import pytest

from face_ops_support import FIXTURES
from fusion2solidcraft.shape import TOLERANCE_MM, deviation
from sclive import converted_live


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", ["fillet_asymmetric", "fillet_variable", "fillet_chord"])
def test_live_fillet_matches_fusions_shape(solidcraft_cli, name):
    """Volume and area do not show two swapped distances or radii, so the surfaces are compared with export.step."""
    path = str(FIXTURES / (name + ".fusion-bundle"))
    with converted_live(solidcraft_cli, path) as (session, report):
        assert all(i["status"] != "fallback" for i in report.items), report.items
        (body,) = session.body_names()
        with zipfile.ZipFile(path) as bundle:
            (fusion,) = session.insert_step(bundle.read("export.step"), 0)
        assert deviation(session, body, fusion).max_mm <= TOLERANCE_MM


@pytest.mark.solidcraft
def test_live_fillets_on_vertical_and_bottom_edges_match_fusions_shape(solidcraft_cli):
    """One box for each fillet: asymmetric, flipped or not, and variable, on a vertical and on a bottom edge."""
    path = str(FIXTURES / "fillet_orientation.fusion-bundle")
    with converted_live(solidcraft_cli, path) as (_, report):
        assert all(i["status"] != "fallback" for i in report.items), report.items
        pairs = report.final_check["pairs"]
        assert len(pairs) == 6 and all(p["max_deviation_mm"] <= TOLERANCE_MM for p in pairs), pairs
