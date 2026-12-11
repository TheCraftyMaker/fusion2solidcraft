import json
import subprocess
import sys
import time

import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.convert import _final_compare, convert
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from scshapes import Box, box_cm
from scbundles import Extent, extrude_feature, profile_pick, rect_sketch, timeline_item
from sclive import live_step
from extrude_support import BOSS_BOX, PLATE_BOX, participant






@pytest.mark.solidcraft
def test_live_fallback_imports_fusion_bodies(make_bundle, solidcraft_cli, tmp_path):
    """An item with no mapping that changes the plate: the plate is removed and the STEP body takes its name."""
    joined_step = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, BOSS_BOX])
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Mystery1", "Mystery")]
    picks = [{"kind": "body", "role": "target", "token": "t1", "name": "Body1", "component": "Body"}]
    joined = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 8))
    joined.update(faces=11, edges=24, volume_cm3=1.075, area_cm2=7.6)
    features = {1: extrude_feature(1, "Extrude1"),
                2: {"index": 2, "name": "Mystery1", "type": "Mystery", "properties": {}, "picks": picks}}
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))], 2: [joined]},
                       steps={2: joined_step}, export=joined_step)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted", "fallback"], report.items
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(1075.0)
        assert report.final_check["ok"] is True, report.final_check
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_fallback_removes_a_merged_join_participant(make_bundle, solidcraft_cli, tmp_path):
    """Two plates side by side, then an item with no mapping that joins both (as Extrude57 in the police station
    design). Fusion merges Body2 into Body1, so components.json lists only Body1 and the result only Body1."""
    merged_step = live_step(solidcraft_cli, tmp_path, [PLATE_BOX, [20, 10, 5, [20, 0, 0]]])
    second = rect_sketch(2, "Sketch2")
    second["transform"] = [1, 0, 0, 2.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude"),
                timeline_item(4, "Mystery1", "Mystery")]
    features = {1: extrude_feature(1, "Extrude1"), 3: extrude_feature(3, "Extrude2", picks=[profile_pick(sketch=2, point=(3.0, 0.5, 0.0))]),
                4: {"index": 4, "name": "Mystery1", "type": "Mystery", "properties": {},
                    "picks": [participant("t1", "Body1"), participant("t2", "Body2")]}}
    merged = box_cm("t1", "Body1", Box(0, 0, 0, 40, 10, 5))
    components = [{"id": "c1", "name": "Body", "bodies": [{"token": "t1", "name": "Body1"}]}]
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: second},
                       results={1: [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))],
                                3: [box_cm("t2", "Body2", Box(20, 0, 0, 40, 10, 5))], 4: [merged]},
                       steps={4: merged_step}, export=merged_step, components=components)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        report = Report()
        convert(load_bundle(path), session, report, lambda *a: None)
        assert [i["status"] for i in report.items] == ["sketch", "converted"] * 2 + ["fallback"], report.items
        bodies = session.measure()["bodies"]
        assert [b["name"] for b in bodies] == ["Body1"]
        assert bodies[0]["volume_mm3"] == pytest.approx(2000.0)
        assert report.final_check["ok"] is True, report.final_check
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_final_compare_leaves_earlier_features_alone(make_bundle, solidcraft_cli, tmp_path):
    """SolidCraft 0.58: body.rename also renames the body that an earlier feature names, when that body is gone. The
    export.step body B takes the name of the removed body B, as `Window (2)` did in the police station design, so the
    final compare must not rename what it imports."""
    export = live_step(solidcraft_cli, tmp_path, [[20, 10, 5, [0, 0, 0]]])
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch")], export=export)
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 1, "width": 1, "height": 1, "body_name": "B"}},
            {"command": "solid.remove", "params": {"bodies": ["B"]}},
            {"command": "solid.box", "params": {"length": 20, "width": 10, "height": 5, "body_name": "Plate"}},
        ])
        assert _final_compare(load_bundle(path), session)["ok"] is True
        assert session.body_names() == ["Plate"]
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
    features = {1: extrude_feature(1, "Extrude1", picks=[profile_pick(point=(3.0, 1.5, 0.0), area=18.0)])}
    plate = box_cm("t1", "Body1", Box(0, 0, 0, 60, 30, 5))
    results = {1: [plate]}
    for k, (x, y) in enumerate(spots, 1):
        s, e = 2 * k, 2 * k + 1
        sketch = rect_sketch(s, "Sketch%d" % (k + 1), 0.2, 0.2)
        sketch["transform"] = [1, 0, 0, x / 10, 0, 1, 0, y / 10, 0, 0, 1, 0.5, 0, 0, 0, 1]
        sketches[s] = sketch
        timeline += [timeline_item(s, sketch["name"], "Sketch"), timeline_item(e, "Extrude%d" % (k + 1), "Extrude")]
        pick = profile_pick(sketch=s, point=(x / 10 + 0.1, y / 10 + 0.1, 0.5), area=0.04)
        features[e] = extrude_feature(e, "Extrude%d" % (k + 1), "Join", extent=Extent(one=("1 mm", 0.1)), picks=[pick])
        body = box_cm("t1", "Body1", Box(0, 0, 0, 60, 30, 6))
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
        assert report.final_check["ok"] is True, report.final_check
    finally:
        session.close()
