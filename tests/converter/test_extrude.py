import json
import subprocess
import sys
import time

import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.session import open_session
from fusion2solidcraft.convert import convert
from fusion2solidcraft.report import Report
from scfakes import FakeSession, box_cm, extrude_feature, live_step, rect_sketch, timeline_item

PARAMS = [
    {"name": "detail_depth", "kind": "user", "expression": "1 mm", "value": 0.1, "unit": "mm", "owner": None, "role": None},
    {"name": "d1", "kind": "model", "expression": "detail_depth * 2", "value": 0.2, "unit": "mm", "owner": 1,
     "role": "AlongDistance"},
]


def context(make_bundle, feature, result=None, bodies=None, params=()):
    path = make_bundle([timeline_item(1, feature["name"], "Extrude")], features={1: feature},
                       results={1: result} if result is not None else None)
    bundle = load_bundle(path)
    return FeatureContext(bundle=bundle, index=1, feature=bundle.feature(1), bodies=bodies or BodyMap(),
                          params=ParamMap(list(params)), session=FakeSession(), sketches={0: "Sketch1"})


def mapped(ctx):
    steps = MAPPERS["Extrude"](ctx)
    assert [s["command"] for s in steps] == ["solid.extrude"]
    return steps[0]["params"]


def test_extrude_is_registered_by_its_timeline_type():
    from fusion2solidcraft.mappers import mapper_for

    assert mapper_for("Extrude") is MAPPERS["Extrude"]
    assert mapper_for("ExtrudeFeature") is MAPPERS["Extrude"]
    assert mapper_for("adsk::fusion::ExtrudeFeature") is MAPPERS["Extrude"]
    assert mapper_for("Mystery") is None


def test_extrude_one_sided_join(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    picks = [{"kind": "body", "role": "participant", "token": "t1", "name": "Plate", "component": "Body"}]
    feature = extrude_feature(1, "Boss", "JoinFeatureOperation", one=("3 mm", 0.3), picks=picks)
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Plate", 0, 0, 0, 20, 10, 8)], bodies))
    assert p == {
        "name": "Boss",
        "sketch": "Sketch1",
        "profiles": [{"point": [5.0, 5.0]}],
        "exact_regions": True,
        "operation": "join",
        "distance": "3 mm",
        "targets": ["Plate"],
    }


def test_extrude_two_sided_cut(make_bundle):
    feature = extrude_feature(1, "Slot", "CutFeatureOperation", extent="TwoSidesFeatureExtentType",
                              one=("2 mm", 0.2), two=("3 mm", 0.3))
    p = mapped(context(make_bundle, feature, []))
    assert p["operation"] == "cut"
    assert p["distance"] == "2 mm" and p["distance2"] == "3 mm"
    assert "direction" not in p and "targets" not in p


def test_extrude_symmetric(make_bundle):
    feature = extrude_feature(1, "Rib", extent="SymmetricFeatureExtentType", one=("4 mm", 0.4), isFullLength=True)
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", 0, 0, -2, 1, 1, 2)]))
    assert p["direction"] == "symmetric" and p["convention"] == "total_distance" and p["distance"] == "4 mm"
    feature["properties"]["isFullLength"] = False
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", 0, 0, -2, 1, 1, 2)]))
    assert p["convention"] == "legacy_per_side"


def test_extrude_through_all_and_negative_direction(make_bundle):
    feature = extrude_feature(1, "Hole", "CutFeatureOperation")
    feature["properties"]["extentOne"] = {"type": "AllExtentDefinition", "isPositiveDirection": False}
    p = mapped(context(make_bundle, feature, []))
    assert p["through_all"] is True and p["direction"] == "negative" and "distance" not in p


def test_extrude_new_body_binds_token(make_bundle):
    bodies = BodyMap()
    bodies.bind("old", "Body1", "Supports")
    feature = extrude_feature(1, "Extrude1")
    ctx = context(make_bundle, feature, [box_cm("t-new", "Body1", 0, 0, 0, 20, 10, 5)], bodies)
    p = mapped(ctx)
    assert p["operation"] == "new"
    assert p["body_name"] == bodies.sc_name("t-new")
    assert p["body_name"] != "Body1"


def test_extrude_new_body_several_bodies(make_bundle):
    feature = extrude_feature(1, "Pegs")
    ctx = context(make_bundle, feature, [box_cm("a", "Peg1", 0, 0, 0, 1, 1, 1), box_cm("b", "Peg2", 5, 0, 0, 6, 1, 1)])
    p = mapped(ctx)
    assert p["body_names"] == ["Peg1", "Peg2"] and "body_name" not in p


def test_extrude_distance_uses_parameter_expression(make_bundle):
    feature = extrude_feature(1, "Extrude1", one=("2 mm", 0.2))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", 0, 0, 0, 1, 1, 1)], params=PARAMS))
    assert p["distance"] == "detail_depth * 2"


def test_extrude_formula_without_unit_uses_the_value(make_bundle):
    feature = extrude_feature(1, "Extrude1", one=("2*3", 0.6))
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", 0, 0, 0, 1, 1, 1)]))
    assert p["distance"] == "6.0 mm"


@pytest.mark.parametrize("change, reason", [
    ({"operation": "NewComponentFeatureOperation"}, "operation"),
    ({"taperAngle": {"expression": "5 deg", "value": 0.087}}, "taper"),
    ({"extentOne": {"type": "ToEntityExtentDefinition"}}, "ToEntityExtentDefinition"),
    ({"startExtent": {"type": "FromEntityStartDefinition"}}, "start"),
    ({"profiles": []}, "profile"),
])
def test_extrude_options_that_do_not_map(make_bundle, change, reason):
    feature = extrude_feature(1, "Extrude1", **change)
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert reason in err.value.reason
    assert err.value.suggestion


def test_extrude_on_a_sketch_that_failed(make_bundle):
    ctx = context(make_bundle, extrude_feature(1, "Extrude1"), [])
    ctx.sketches[0] = None
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "sketch" in err.value.reason


def test_extrude_start_offset(make_bundle):
    feature = extrude_feature(1, "Extrude1", startExtent={"type": "OffsetStartDefinition",
                                                          "offset": {"expression": "1 mm", "value": 0.1}})
    p = mapped(context(make_bundle, feature, [box_cm("t1", "Body1", 0, 0, 0, 1, 1, 1)]))
    assert p["start_offset"] == "1 mm"


PLATE_BOX = [20, 10, 5, [0, 0, 0]]
BOSS_BOX = [5, 5, 3, [5, 2.5, 5]]


@pytest.mark.solidcraft
def test_live_extrude_fixture(make_bundle, solidcraft_cli, tmp_path):
    """A new 5 mm plate (20 x 10 mm), then a 5 x 5 mm boss in its middle: a two-sided join, 3 mm up and 2 mm
    down into the plate."""
    boss = rect_sketch(2, "Sketch2", 0.5, 0.5)
    boss["transform"] = [1, 0, 0, 0.5, 0, 1, 0, 0.25, 0, 0, 1, 0.5, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude")]
    picks = [{"kind": "body", "role": "participant", "token": "t1", "name": "Body1", "component": "Body"}]
    features = {
        1: extrude_feature(1, "Extrude1", one=("5 mm", 0.5)),
        3: extrude_feature(3, "Extrude2", "JoinFeatureOperation", extent="TwoSidesFeatureExtentType",
                           one=("3 mm", 0.3), two=("detail_depth * 2", 0.2), sketch=2, point=(0.25, 0.25),
                           picks=picks),
    }
    plate = box_cm("t1", "Body1", 0, 0, 0, 20, 10, 5)
    joined = box_cm("t1", "Body1", 0, 0, 0, 20, 10, 8)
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
        assert report.final_check == {"ok": True, "reasons": []}
        session.batch([{"command": "parameters.change", "params": {"name": "detail_depth", "expression": "2 mm"}}])
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(1075.0)
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_fallback_imports_fusion_bodies(make_bundle, solidcraft_cli, tmp_path):
    """An item with no mapping that changes the plate: the plate is removed and the STEP body takes its name."""
    joined_step = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, BOSS_BOX])
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Mystery1", "Mystery")]
    picks = [{"kind": "body", "role": "target", "token": "t1", "name": "Body1", "component": "Body"}]
    joined = box_cm("t1", "Body1", 0, 0, 0, 20, 10, 8)
    joined.update(faces=11, edges=24, volume_cm3=1.075, area_cm2=7.6)
    features = {1: extrude_feature(1, "Extrude1"),
                2: {"index": 2, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": picks}}
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", 0, 0, 0, 20, 10, 5)], 2: [joined]},
                       steps={2: joined_step}, export=joined_step)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted", "fallback"], report.items
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(1075.0)
        assert report.final_check == {"ok": True, "reasons": []}
    finally:
        session.close()


def _tree_memory_mb(pid):
    """(private, working set) memory in MB of a process and its child processes (Windows), or None elsewhere."""
    if sys.platform != "win32":
        return None
    command = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,PrivatePageCount,WorkingSetSize"
               " | ConvertTo-Json")
    procs = json.loads(subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                                      text=True).stdout)
    tree, grew = {pid}, True
    while grew:
        grew = False
        for proc in procs:
            if proc["ParentProcessId"] in tree and proc["ProcessId"] not in tree:
                tree.add(proc["ProcessId"])
                grew = True
    mine = [proc for proc in procs if proc["ProcessId"] in tree]
    return (round(sum(int(p["PrivatePageCount"]) for p in mine) / 1e6),
            round(sum(int(p["WorkingSetSize"]) for p in mine) / 1e6))


@pytest.mark.solidcraft
def test_live_long_conversion(make_bundle, solidcraft_cli, tmp_path):
    """62 items: a 60 x 30 x 5 mm plate, then 30 sketches with a 2 x 2 mm square and 30 joins of 1 mm on the plate."""
    n = 30
    spots = [(3 + 6 * (k % 10), 5 + 10 * (k // 10)) for k in range(n)]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    sketches = {0: rect_sketch(0, "Sketch1", 6.0, 3.0)}
    features = {1: extrude_feature(1, "Extrude1")}
    plate = box_cm("t1", "Body1", 0, 0, 0, 60, 30, 5)
    results = {1: [plate]}
    picks = [{"kind": "body", "role": "participant", "token": "t1", "name": "Body1", "component": "Body"}]
    for k, (x, y) in enumerate(spots, 1):
        s, e = 2 * k, 2 * k + 1
        sketch = rect_sketch(s, "Sketch%d" % (k + 1), 0.2, 0.2)
        sketch["transform"] = [1, 0, 0, x / 10, 0, 1, 0, y / 10, 0, 0, 1, 0.5, 0, 0, 0, 1]
        sketches[s] = sketch
        timeline += [timeline_item(s, sketch["name"], "Sketch"), timeline_item(e, "Extrude%d" % (k + 1), "Extrude")]
        features[e] = extrude_feature(e, "Extrude%d" % (k + 1), "JoinFeatureOperation", one=("1 mm", 0.1), sketch=s,
                                      point=(0.1, 0.1), picks=picks)
        body = box_cm("t1", "Body1", 0, 0, 0, 60, 30, 6)
        body.update(faces=6 + 5 * k, edges=12 + 12 * k, volume_cm3=(9000 + 4 * k) / 1000.0,
                    area_cm2=(2 * (1800 + 300 + 150) + 8 * k) / 100.0)
        results[e] = [body]
    export = live_step(solidcraft_cli, tmp_path, [[60, 30, 5, [0, 0, 0]]] + [[2, 2, 1, [x, y, 5]] for x, y in spots])
    path = make_bundle(timeline, features=features, sketches=sketches, results=results, export=export)

    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        pid = session._client._proc.pid
        start_mb = _tree_memory_mb(pid)
        times = []
        last = [time.perf_counter()]

        def progress(index, total, label):
            now = time.perf_counter()
            times.append(now - last[0])
            last[0] = now

        report = Report()
        began = time.perf_counter()
        convert(load_bundle(path), session, report, progress)
        total_s = time.perf_counter() - began
        end_mb = _tree_memory_mb(pid)
        print("\nlong conversion: %d items in %.2f s, %.3f s per item (max %.3f s); SolidCraft memory "
              "(private, working set) %s MB at start, %s MB at end" % (len(times), total_s, total_s / len(times),
                                                                       max(times), start_mb, end_mb))
        statuses = [i["status"] for i in report.items]
        assert len(statuses) == 62
        assert statuses.count("converted") == 31 and statuses.count("sketch") == 31, report.items
        assert report.final_check == {"ok": True, "reasons": []}
    finally:
        session.close()
