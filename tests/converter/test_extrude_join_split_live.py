import pytest

from fusion2solidcraft.launch import open_session
from scshapes import Box, box_cm
from scbundles import Extent, extrude_feature, profile_pick, rect_sketch, timeline_item
from sclive import converted_live


def two_rectangles(index):
    """Sketch2: two 4 x 4 mm rectangles on the plane z = 5 mm, the top of the plate. One lies on the plate, the other
    (x from 30 mm) is off the plate."""
    sketch = rect_sketch(index, "Sketch2")
    curves = []
    for tag, x0 in (("a", 0.5), ("b", 3.0)):
        pts = [[x0, 0.2, 0], [x0 + 0.4, 0.2, 0], [x0 + 0.4, 0.6, 0], [x0, 0.6, 0]]
        curves += [{"id": "%s%d" % (tag, i), "type": "SketchLine", "construction": False, "reference": False,
                    "geometry": {"start": pts[i], "end": pts[(i + 1) % 4]}, "projected_from": None} for i in range(4)]
    sketch["curves"] = curves
    sketch["transform"] = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0.5, 0, 0, 0, 1]
    return sketch


def plate_and_pin_step(cli, folder):
    """STEP bytes of the design that Fusion makes: a plate with a boss on it, and a pin in the air as a body of its own."""
    session = open_session(cli=cli, allow_paths=[str(folder)])
    try:
        box = {"length": 20, "width": 10, "height": 5, "corner": [0, 0, 0], "body_name": "A"}
        session.batch([
            {"command": "solid.box", "params": box},
            {"command": "solid.box", "params": {"length": 4, "width": 4, "height": 3, "corner": [5, 2, 5],
                                                "operation": "join", "targets": ["A"]}},
            {"command": "solid.box", "params": {"length": 4, "width": 4, "height": 3, "corner": [30, 2, 5],
                                                "body_name": "C", "operation": "new"}},
        ])
        path = folder / "export.step"
        session._command("file.export_step", {"path": str(path)})
        return path.read_bytes()
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_join_profile_that_touches_nothing_becomes_a_body(make_bundle, solidcraft_cli, tmp_path):
    """SolidCraft keeps a joined piece that touches nothing inside the target body. Fusion makes a body of it."""
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch"), timeline_item(3, "Extrude2", "Extrude")]
    picks = [profile_pick(sketch=2, point=(0.7, 0.4, 0.5), area=0.16), profile_pick(sketch=2, point=(3.2, 0.4, 0.5), area=0.16)]
    features = {
        1: extrude_feature(1, "Extrude1", extent=Extent(one=("5 mm", 0.5))),
        3: extrude_feature(3, "Extrude2", "Join", extent=Extent(one=("3 mm", 0.3)), picks=picks),
    }
    plate = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))
    joined = box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 8))
    joined.update(faces=11, edges=24, volume_cm3=1.048, area_cm2=7.48)
    pin = box_cm("t2", "Body2", Box(30, 2, 5, 34, 6, 8))
    export = plate_and_pin_step(solidcraft_cli, tmp_path)
    path = make_bundle(timeline, features=features, sketches={0: rect_sketch(0), 2: two_rectangles(2)},
                       results={1: [plate], 3: [joined, pin]}, export=export)
    with converted_live(solidcraft_cli, path, tmp_path) as (session, report):
        assert [i["status"] for i in report.items] == ["sketch", "converted", "sketch", "converted"], report.items
        assert all(not i["losses"] for i in report.items if i["status"] == "converted")
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes == {"Body1": pytest.approx(1048.0), "Body2": pytest.approx(48.0)}
        assert report.final_check["ok"] is True, report.final_check
