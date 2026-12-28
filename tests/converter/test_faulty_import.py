"""The import of a body with edges shorter than the tolerance of its STEP file: SolidCraft finds it faulty and refuses
to cut it, and reads it well at a finer tolerance."""
import sys
import tempfile
import zipfile
from pathlib import Path

import pytest

from fusion2solidcraft import session as sc
from fusion2solidcraft.mcp_client import McpClient, McpServerExited
from fusion2solidcraft.session import SolidCraftSession
from fusion2solidcraft.step_tolerance import FINE_TOLERANCE_MM, at_fine_tolerance, only_short_edges

FAKE = str(Path(__file__).resolve().parent.parent / "fakes" / "mcp_server.py")
BUNDLES = Path(__file__).resolve().parent.parent / "fixtures" / "bundles"
# A Fusion file also has a unit of one metre, which its tolerance does not use.
STEP = (b"#1=(\r\nLENGTH_UNIT()\r\nNAMED_UNIT(*)\r\nSI_UNIT(.MILLI.,.METRE.)\r\n);\n#3=(\r\nLENGTH_UNIT()\r\nSI_UNIT($,.METRE.)\r\n);\n"
        b"#2=UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(0.01),#1,'DISTANCE_ACCURACY_VALUE','');\n")
FINE = STEP.replace(b"LENGTH_MEASURE(0.01)", b"LENGTH_MEASURE(0.001)")
SHORT = ("solid 'Body1': needs repair before it can be modelled: SMLib's check fails it: 12 failed tests: SmEdgeuse::Test #11 Bad "
         "UVTrimCurve: Edgeuse->UVTrimCurve has zero length (x8) on edges 1, 2; SmEdge::Test #7 Bad Edge Length: Edge Length less "
         "than Edge tolerance (x4) on edges 1, 2")
COINCIDENT = ("solid 'Body1': needs repair before it can be modelled: SMLib's check fails it: 37 failed tests: SmFace::Test #33 Face "
              "has Coincident Edges: Face has Coincident Edges.; SmEdge::Test #7 Bad Edge Length (x12) on edges 1, 2")
NOTE = "solid 'Body1': the file states a tolerance of 0.01 mm, but the part has edges as short as 3.794e-3 mm: read at 9.486e-4 mm"
GAPS = "solid 'Body1': 4 edges lie off their faces' surfaces by more than 0.001 mm: their tolerances are the gaps they have"
COVERED = ("solid 'Body1': 1 edges lie off their faces' surfaces (up to 3.055e-3 mm, the edge from (8.543, 2.200, -0.660) to "
           "(3.764, 2.200, 0.357)): their tolerances cover the gaps")
CREASES = "solid 'Body1': 2 spline faces kept to the piece of their surface between creases beyond them"
SURFACES = "solid 'Body1': imported as surfaces: its faces do not close"


@pytest.fixture
def session():
    client = McpClient([sys.executable, FAKE])
    client.start()
    made = SolidCraftSession(client, tempfile.mkdtemp(prefix="f2s-test-"))
    yield made
    made.close()


def imported(session, replies, data=STEP):
    """Import `data` while the server gives `replies`. Returns the STEP bytes of each file.insert_step."""
    session._client.call("flags", {"insert_replies": replies})
    assert session.import_step(data, ["Wall", "Roof"]) == ["Wall", "Roof"]
    assert session.body_names() == ["B", "C", "Wall", "Roof"]
    calls = session._client.call("log", {})["calls"]
    return [Path(c[1]["path"]).read_bytes() for c in calls if c[0] == sc.CMD_IMPORT_STEP]


@pytest.mark.parametrize("notes", [[GAPS], [COVERED, CREASES]])
def test_a_body_with_short_edges_is_read_again_at_the_fine_tolerance(session, notes):
    assert imported(session, [{"warnings": [CREASES, NOTE, SHORT]}, {"warnings": notes}]) == [STEP, FINE]


@pytest.mark.parametrize("warnings", [[], [NOTE], [COINCIDENT], [SHORT, COINCIDENT]])
def test_another_body_is_read_once(session, warnings):
    assert imported(session, [{"warnings": warnings}]) == [STEP]


@pytest.mark.parametrize("second", [{"warnings": [SHORT]}, {"warnings": [COINCIDENT]}, {"warnings": [SURFACES]},
                                    {"bodies": ["X1"]}, {"refused": True}])
def test_a_second_import_that_is_no_better_gives_way_to_the_file_as_it_is(session, second):
    assert imported(session, [{"warnings": [SHORT]}, second, {"warnings": [SHORT]}]) == [STEP, FINE, STEP]


@pytest.mark.parametrize("data", [b"ISO-10303-21;", FINE, STEP.replace(b".MILLI.", b".CENTI."), STEP.replace(b".MILLI.", b"$")])
def test_a_file_without_a_coarser_tolerance_in_mm_is_read_once(session, data):
    assert imported(session, [{"warnings": [SHORT]}], data) == [data]


def test_a_server_exit_during_the_second_import_stays_fatal(session):
    session._client.call("flags", {"insert_replies": [{"warnings": [SHORT]}, {"exit": True}]})
    with pytest.raises(McpServerExited):
        session.import_step(STEP, ["Wall", "Roof"])


def test_only_short_edges_reads_the_failed_tests():
    assert only_short_edges([NOTE, SHORT])
    assert not only_short_edges(["solid 'Body1': needs repair before it can be modelled"])


def test_at_fine_tolerance_reads_the_files_that_fusion_writes():
    with zipfile.ZipFile(BUNDLES / "loft_guides.fusion-bundle") as bundle:
        data = bundle.read("export.step")
    assert data.count(b"LENGTH_MEASURE(0.01)") > 0
    assert at_fine_tolerance(data) == data.replace(b"LENGTH_MEASURE(0.01)", b"LENGTH_MEASURE(0.001)")


def test_at_fine_tolerance_changes_every_length_uncertainty_and_nothing_else():
    assert FINE_TOLERANCE_MM == 0.001
    assert at_fine_tolerance(STEP + STEP) == FINE + FINE
