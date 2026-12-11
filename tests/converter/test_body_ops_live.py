import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, FeatureContext
from fusion2solidcraft.convert import convert
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from body_ops_support import BUNDLES


def run_fixture(name, solidcraft_cli, tmp_path):
    report = Report()
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        convert(load_bundle(str(BUNDLES / (name + ".fusion-bundle"))), session, report, lambda *a: None)
        bodies = {b["name"]: b for b in session.measure()["bodies"]}
    finally:
        session.close()
    return report, bodies


def statuses(report):
    return [(i["name"], i["status"]) for i in report.items]


@pytest.mark.solidcraft
def test_live_remove(solidcraft_cli, tmp_path):
    """Body2 is removed: SolidCraft keeps Body1 only."""
    report, bodies = run_fixture("remove", solidcraft_cli, tmp_path)
    assert statuses(report)[-1] == ("RemoveBody-Body2", "converted"), report.items
    assert not report.items[-1]["losses"] and list(bodies) == ["Body1"]
    assert report.final_check["ok"] is True, report.final_check


@pytest.mark.solidcraft
def test_live_split_body(solidcraft_cli, tmp_path):
    """Split1 cuts Body1 with the faces of Body2 (three pieces); Split2 cuts Body5 with a sketch line (two pieces)."""
    report, bodies = run_fixture("split_body", solidcraft_cli, tmp_path)
    by_name = dict(statuses(report))
    assert by_name["Split1"] == "converted" and by_name["Split2"] == "converted", report.items
    assert report.final_check["ok"] is True, report.final_check
    assert len(bodies) == 6


def expected_below(kind):
    """Volume in mm3 of the part of the 10 mm cube (1000 mm3) under the curve (sketch y below it), 10 mm deep."""
    if kind == "spline":  # the parabola y = 2 + 12 t - 12 t^2 at x = -5 + 20 t: its area over x in 0..10 is 47.5 mm2
        return 475.0
    cy, r, n = -10.0 / 3, 34.0 / 3, 100000  # the arc through (-5, 2), (5, 8), (15, 2): y over x in 0..10, midpoint rule
    area = sum(min(10.0, max(0.0, cy + (r * r - (5.0 - (i + 0.5) / n * 10.0) ** 2) ** 0.5)) for i in range(n)) * 10.0 / n
    return area * 10.0


@pytest.mark.solidcraft
@pytest.mark.parametrize("kind", ["arc", "spline"])
def test_live_split_by_a_sketch_curve(solidcraft_cli, kind):
    """A box split by an arc or a spline (probe p6): the sketch feature id from the sketch.create reply and the curve id
    from the curve map give two bodies."""
    from fusion2solidcraft.sketches import sketch_build
    from sketch_records import curve, nurbs, sketch as sketch_record, PMAP
    geometry = {"SketchArc": {"center": [0.5, -0.3333333333, 0], "normal": [0, 0, 1], "reference_vector": [1, 0, 0],
                              "radius": 1.1333333333, "start_angle": 0.0, "end_angle": 3.0, "start": [1.5, 0.2, 0],
                              "end": [-0.5, 0.2, 0]},
                "SketchFittedSpline": nurbs([[-0.5, 0.2, 0], [0.5, 0.8, 0], [1.5, 0.2, 0]], 2)}
    ctype = "SketchArc" if kind == "arc" else "SketchFittedSpline"
    record = sketch_record([curve("k", ctype, geometry[ctype])], name="SplitS")
    steps, losses, ids = sketch_build(2, record, PMAP)
    box = {"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "corner": [0, 0, 0],
                                              "operation": "new", "body_name": "A", "name": "A"}}
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch([box] + steps)
        feature = results[1]["sketch"]
        ctx = FeatureContext(bundle=None, index=3, feature={}, bodies=BodyMap(), params=ParamMap([]), session=session,
                             sketch_refs={2: (feature, ids)})
        sketch_id, line = ctx.sketch_ref(2, "k")
        reply = session.batch([{"command": "solid.split_body", "params": {"body": "A", "sketch": sketch_id, "line": line}}])[0]
        measured = session.measure()["bodies"]
        bodies = [b["name"] for b in measured]
    finally:
        session.close()
    assert isinstance(feature, int) and len(bodies) == 2, (reply, bodies)
    volumes = {b["name"]: b["volume_mm3"] for b in measured}
    assert sum(volumes.values()) == pytest.approx(1000.0)
    below = expected_below(kind)
    assert sorted(volumes.values()) == pytest.approx(sorted([below, 1000.0 - below]), rel=1e-3), volumes
    # SolidCraft keeps the name A on the side to the right of the curve's direction: below the spline (drawn left to right),
    # above the arc (drawn right to left).
    assert volumes["A"] == pytest.approx(below if kind == "spline" else 1000.0 - below, rel=1e-3), volumes


@pytest.mark.solidcraft
def test_live_combine(solidcraft_cli, tmp_path):
    """Combine1 joins Body2 to Body1 (2.15 cm3); Combine2 cuts Body3 from it (1.79 cm3)."""
    report, bodies = run_fixture("combine", solidcraft_cli, tmp_path)
    by_name = dict(statuses(report))
    assert by_name["Combine1"] == "converted" and by_name["Combine2"] == "converted", report.items
    assert [b["volume_mm3"] for b in bodies.values()] == [pytest.approx(1790.0)]
    assert report.final_check["ok"] is True, report.final_check


@pytest.mark.solidcraft
def test_live_move(solidcraft_cli, tmp_path):
    """Move1 moves Body1 3 cm along X."""
    report, bodies = run_fixture("move", solidcraft_cli, tmp_path)
    assert dict(statuses(report))["Move1"] == "converted", report.items
    (body,) = bodies.values()
    assert body["bbox"]["min"][0] == pytest.approx(30.0) and body["bbox"]["max"][0] == pytest.approx(50.0)
    assert report.final_check["ok"] is True, report.final_check


@pytest.mark.solidcraft
def test_live_copy_paste_body(solidcraft_cli, tmp_path):
    """CopyPasteBodies1 makes Body2 as a copy of Body1, in the same place."""
    report, bodies = run_fixture("copy_paste_body", solidcraft_cli, tmp_path)
    assert dict(statuses(report))["CopyPasteBodies1"] == "converted", report.items
    assert sorted(bodies) == ["Body1", "Body2"]
    assert report.final_check["ok"] is True, report.final_check
