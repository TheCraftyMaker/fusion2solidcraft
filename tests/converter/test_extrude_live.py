import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.convert import convert
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from fusion2solidcraft.session import StepFailed
from scshapes import Box, box_cm
from scbundles import Extent, extrude_feature, profile_pick, rect_sketch, timeline_item
from sclive import live_step
from extrude_support import BOSS_BOX, PARAMS, PLATE_BOX, participant, task8_bundle






@pytest.mark.solidcraft
def test_live_extrude_fixture(make_bundle, solidcraft_cli, tmp_path):
    """A new 5 mm plate (20 x 10 mm), then a 5 x 5 mm boss in its middle: a two-sided join, 3 mm up and 2 mm
    down into the plate."""
    boss = rect_sketch(2, "Sketch2", 0.5, 0.5)
    boss["transform"] = [1, 0, 0, 0.5, 0, 1, 0, 0.25, 0, 0, 1, 0.5, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude")]
    features = {
        1: extrude_feature(1, "Extrude1", extent=Extent(one=("5 mm", 0.5))),
        3: extrude_feature(3, "Extrude2", "Join",
                           extent=Extent("TwoSides", one=("3 mm", 0.3), two=("detail_depth * 2", 0.2)),
                           picks=[profile_pick(sketch=2, point=(0.75, 0.5, 0.5), area=0.25)]),
    }
    plate = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))
    joined = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 8))
    joined.update(faces=11, edges=24, volume_cm3=(1000 + 75) / 1000.0, area_cm2=(700 + 60) / 100.0)
    params = [dict(PARAMS[0])]
    export = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, BOSS_BOX])
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: boss},
                       results={1: [plate], 3: [joined]}, parameters=params, export=export)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted", "sketch", "converted"], report.items
        assert all(not i["losses"] for i in report.items if i["status"] == "converted")
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(1075.0)
        assert report.final_check["ok"] is True, report.final_check
        session.batch([{"command": "parameters.change", "params": {"name": "detail_depth", "expression": "2 mm"}}])
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(1075.0)
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_cut_only_cuts_its_participant(make_bundle, solidcraft_cli, tmp_path):
    """Two 20 x 10 x 5 mm plates 10 mm apart. A 2 mm deep slot sketched across both cuts only Body1 in Fusion."""
    slot = rect_sketch(4, "Sketch3", 2.0, 0.2)
    slot["transform"] = [1, 0, 0, 1.5, 0, 1, 0, 0.4, 0, 0, 1, 0, 0, 0, 0, 1]
    second = rect_sketch(2, "Sketch2")
    second["transform"] = [1, 0, 0, 3.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude"),
                timeline_item(4, "Sketch3", "Sketch"), timeline_item(5, "Extrude3", "Extrude")]
    features = {
        1: extrude_feature(1, "Extrude1"),
        3: extrude_feature(3, "Extrude2", picks=[profile_pick(sketch=2, point=(4.0, 0.5, 0.0))]),
        5: extrude_feature(5, "Extrude3", "Cut", extent=Extent(one=("2 mm", 0.2)),
                           picks=[profile_pick(sketch=4, point=(2.5, 0.5, 0.0), area=0.4), participant("t1", "Body1")]),
    }
    plate1, plate2 = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5)), box_cm("t2", "Body2", Box(30, 0, 0, 50, 10, 5))
    notched = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))
    notched.update(faces=10, edges=24, volume_cm3=0.98, area_cm2=7.2)
    export = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, [20, 10, 5, [30, 0, 0]]])
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: second, 4: slot},
                       results={1: [plate1], 3: [plate2], 5: [notched]}, export=export)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted"] * 3, report.items
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes == {"Body1": pytest.approx(980.0), "Body2": pytest.approx(1000.0)}
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_task8_extrudes_convert(make_bundle, solidcraft_cli):
    """The Task 8 records from Fusion, converted in SolidCraft. Every Extrude converts: the symmetric Extrude2 records
    isFullLength, the TwoSides Extrude3 maps its two distances, and the Intersect Extrude6 carries its participant pick
    (Body2), so SolidCraft does not take Body1 (see test_live_solidcraft_intersect_takes_untouched_bodies)."""
    session = open_session(cli=solidcraft_cli)
    try:
        report = Report()
        convert(load_bundle(task8_bundle(make_bundle)), session, report, lambda *a: None)
        statuses = {i["index"]: i["status"] for i in report.items}
        assert statuses == {0: "sketch", 1: "converted", 2: "sketch", 3: "converted", 4: "sketch", 5: "converted",
                            6: "sketch", 7: "converted", 8: "sketch", 9: "converted", 10: "sketch",
                            11: "converted"}, report.items
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes == {"Body1": pytest.approx(1052.3, rel=1e-3), "Body2": pytest.approx(293.6, rel=1e-3),
                           "Body3": pytest.approx(628.3, rel=1e-3)}
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_solidcraft_intersect_takes_untouched_bodies(solidcraft_cli):
    """SolidCraft 0.58: an intersect with all_bodies_touched also takes a body it does not touch, and removes it or
    refuses the step. Fusion leaves such a body as it is. When this test fails, SolidCraft follows Fusion and an
    intersect without participant picks can convert."""
    session = open_session(cli=solidcraft_cli)
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 25, "width": 10, "height": 5, "corner": [0, 0, 0],
                                                "body_name": "Far"}},
            {"command": "solid.cylinder", "params": {"radius": 5, "height": 10, "base": [50, 0, -5],
                                                     "body_name": "Near", "operation": "new"}},
            {"command": "sketch.create", "params": {"name": "S", "plane": "XY"}},
            {"command": "sketch.line", "params": {"points": [[48, -10], [60, -10], [60, 10], [48, 10], [48, -10]]}},
            {"command": "sketch.finish", "params": {}},
        ])
        try:
            session.batch([{"command": "solid.extrude", "params": {
                "sketch": "S", "profiles": [0], "exact_regions": True, "operation": "intersect", "distance": "5 mm",
                "all_bodies_touched": True}}])
        except StepFailed as err:
            assert "Far" in err.message
            return
        assert "Far" not in session.body_names()
    finally:
        session.close()
