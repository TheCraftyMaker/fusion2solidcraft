import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.convert import convert
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from face_ops_support import FIXTURES


def convert_fixture(name, cli):
    session = open_session(cli=cli)
    try:
        report = Report()
        convert(load_bundle(str(FIXTURES / (name + ".fusion-bundle"))), session, report, lambda *a: None)
        return report, session.measure()["bodies"]
    finally:
        session.close()


def status_of(report, index):
    return next(i for i in report.items if i["index"] == index)


@pytest.mark.solidcraft
def test_live_offset_faces(solidcraft_cli):
    """A 20 x 10 x 10 mm block, its top face pressed 3 mm up (the user parameter press): 2600 mm3."""
    report, bodies = convert_fixture("offset_faces", solidcraft_cli)
    item = status_of(report, 2)
    assert item["status"] == "converted" and not item["losses"], item
    assert bodies[0]["volume_mm3"] == pytest.approx(2600.0)


@pytest.mark.solidcraft
def test_live_delete_face(solidcraft_cli):
    """The through hole of Extrude2 is taken out again: the block is whole, 2000 mm3 with 6 faces."""
    report, bodies = convert_fixture("delete_face", solidcraft_cli)
    item = status_of(report, 4)
    assert item["status"] == "converted" and not item["losses"], item
    assert (bodies[0]["volume_mm3"], bodies[0]["faces"]) == (pytest.approx(2000.0), 6)


@pytest.mark.solidcraft
def test_live_fillet(solidcraft_cli):
    """The four vertical edges of the block are rounded with fillet_r (2 mm): 1965.66 mm3 with 10 faces."""
    report, bodies = convert_fixture("fillet", solidcraft_cli)
    item = status_of(report, 2)
    assert item["status"] == "converted" and not item["losses"], item
    assert (bodies[0]["volume_mm3"], bodies[0]["faces"]) == (pytest.approx(1965.66, rel=1e-4), 10)


@pytest.mark.solidcraft
def test_live_shell(solidcraft_cli):
    """The block is hollowed from its top face with a wall of 2 mm (the user parameter wall): 1232 mm3."""
    report, bodies = convert_fixture("shell", solidcraft_cli)
    item = status_of(report, 2)
    assert item["status"] == "converted" and not item["losses"], item
    assert bodies[0]["volume_mm3"] == pytest.approx(1232.0)


@pytest.mark.solidcraft
@pytest.mark.parametrize("name, parameter, value, volume", [
    ("offset_faces", "press", "5 mm", 3000.0),
    ("shell", "wall", "1 mm", 2000.0 - 18 * 8 * 9),
])
def test_live_feature_follows_its_user_parameter(solidcraft_cli, name, parameter, value, volume):
    """The converted feature uses the user parameter, so a new value moves the geometry."""
    session = open_session(cli=solidcraft_cli)
    try:
        convert(load_bundle(str(FIXTURES / (name + ".fusion-bundle"))), session, Report(), lambda *a: None)
        session.batch([{"command": "parameters.change", "params": {"name": parameter, "expression": value}}])
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(volume)
    finally:
        session.close()
