import pytest

from fusion2solidcraft.launch import open_session
from fusion2solidcraft.sketches import sketch_steps
from sketch_records import PMAP

POLICE_BUNDLE = r"C:\source\personal\fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle"


def _regions(session, steps, name):
    results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": name}},
                                     {"command": "sketch.inspect", "params": {"sketch": name}}])
    return [p["area_mm2"] for p in results[-1]["profiles"]]


def _has_area(areas, want):
    return any(abs(a - want) <= 1e-3 * want for a in areas)


@pytest.mark.solidcraft
def test_live_offset_whose_end_fusion_moved_keeps_the_inner_region(solidcraft_cli):
    from test_sketch_regions import moved_end_sketch

    steps, _ = sketch_steps(2, moved_end_sketch(), PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        areas = _regions(session, steps, "Moved")
    finally:
        session.close()
    assert _has_area(areas, 378.0), areas  # the 27 x 14 mm region inside oa, ob, oc and the wall


@pytest.mark.solidcraft
@pytest.mark.parametrize("index, area_mm2", [(106, 9.63374), (116, 8.4995), (197, 0.714976), (230, 3.0182)])
def test_live_police_sketch_has_the_fusion_profile_area(solidcraft_cli, index, area_mm2):
    """Sketch 106 has an offset whose end Fusion moved. Sketches 116, 197 and 230 repeat projected curves."""
    import json
    import os
    import zipfile

    if not os.path.exists(POLICE_BUNDLE):
        pytest.skip("police bundle not found")
    with zipfile.ZipFile(POLICE_BUNDLE) as bundle:
        record = json.loads(bundle.read(f"designs/root/sketches/{index}.json"))
    steps, _ = sketch_steps(index, record, PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        areas = _regions(session, steps, record["name"])
    finally:
        session.close()
    assert _has_area(areas, area_mm2), sorted(areas)
