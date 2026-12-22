import pytest

from fusion2solidcraft.check import AREA_REL, BBOX_MM, VOLUME_REL, check_result, sc_body, size_differences
from scshapes import Box, box_cm, box_mm


def measured(*bodies):
    return {"bodies": [dict(b, name="Body%d" % i) for i, b in enumerate(bodies, 1)]}


def test_exact_match_passes_and_pairs_the_token():
    out = check_result(measured(box_mm(Box(0, 0, 0, 20, 10, 5))), {"bodies": [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))]})
    assert out.ok and out.reasons == []
    assert out.pairs == {"t1": "Body1"}


def test_body_count_differs():
    out = check_result(measured(box_mm(Box(0, 0, 0, 1, 1, 1)), box_mm(Box(5, 5, 5, 6, 6, 6))),
                       {"bodies": [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1))]})
    assert not out.ok
    assert "body count" in out.reasons[0]


def test_face_and_edge_counts_must_agree():
    out = check_result(measured(box_mm(Box(0, 0, 0, 1, 1, 1), edges=13)), {"bodies": [box_cm("t1", "B", Box(0, 0, 0, 1, 1, 1))]})
    assert not out.ok
    assert "edges" in out.reasons[0]


@pytest.mark.parametrize("factor, ok", [(0.9, True), (1.1, False)])
def test_check_tolerances(factor, ok):
    expected = {"bodies": [box_cm("t1", "B", Box(0, 0, 0, 20, 10, 5))]}
    base = box_mm(Box(0, 0, 0, 20, 10, 5))

    vol = dict(base, volume_mm3=base["volume_mm3"] * (1 + VOLUME_REL * factor))
    assert check_result(measured(vol), expected).ok is ok

    area = dict(base, area_mm2=base["area_mm2"] * (1 - AREA_REL * factor))
    assert check_result(measured(area), expected).ok is ok

    bbox = dict(base, bbox={"min": [0, 0, 0], "max": [20, 10, 5 + BBOX_MM * factor]})
    assert check_result(measured(bbox), expected).ok is ok


def test_volume_off_by_1e_3_names_the_volume():
    base = box_mm(Box(0, 0, 0, 20, 10, 5))
    out = check_result(measured(dict(base, volume_mm3=base["volume_mm3"] * 1.001)),
                       {"bodies": [box_cm("t1", "B", Box(0, 0, 0, 20, 10, 5))]})
    assert not out.ok
    assert "volume" in out.reasons[0]


def test_nested_bbox_form_is_read():
    body = box_cm("t1", "B", Box(0, 0, 0, 2, 2, 2))
    body["bbox_cm"] = [[0, 0, 0], [0.2, 0.2, 0.2]]
    assert check_result(measured(box_mm(Box(0, 0, 0, 2, 2, 2))), {"bodies": [body]}).ok


def test_pairing_prefers_the_mapped_name():
    a = box_mm(Box(0, 0, 0, 1, 1, 1))
    m = {"bodies": [dict(a, name="Other"), dict(a, name="Mine")]}
    out = check_result(m, {"bodies": [box_cm("t1", "B", Box(0, 0, 0, 1, 1, 1))] * 1 + [box_cm("t2", "C", Box(0, 0, 0, 1, 1, 1))]},
                       names={"t2": "Other", "t1": "Mine"})
    assert out.ok and out.pairs == {"t1": "Mine", "t2": "Other"}


def test_bbox_must_have_six_numbers():
    body = box_cm("t1", "B", Box(0, 0, 0, 2, 2, 2))
    body["bbox_cm"] = [0, 0, 0, 0.2, 0.2]
    with pytest.raises(ValueError):
        check_result(measured(box_mm(Box(0, 0, 0, 2, 2, 2))), {"bodies": [body]})


@pytest.mark.parametrize("scale, pairing, ok", [(1.001, False, False), (1.001, True, True), (1.05, True, False)])
def test_pairing_limits_are_wider_for_the_shape_check(scale, pairing, ok):
    mine = dict(box_mm(Box(0, 0, 0, 20, 10, 5)), volume_mm3=1000.0 * scale)
    out = check_result(measured(mine), {"bodies": [box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5))]}, counts=False,
                       pairing=pairing)
    assert out.ok is ok


def test_final_compare_pairs_a_body_that_the_shape_check_accepted():
    from fusion2solidcraft.check import fusion_body, geometry_partners, sc_body

    mine = sc_body(dict(box_mm(Box(0, 0, 0, 20, 10, 5)), volume_mm3=1002.0, name="Body1"))
    theirs = fusion_body(box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 5)))
    assert geometry_partners([mine], theirs) == [mine]


def test_a_surface_body_has_no_volume_and_matches_fusions_zero():
    """SolidCraft measures no volume for an open body and Fusion records 0."""
    measured = sc_body({"name": "B", "faces": 4, "edges": 12, "volume_mm3": None, "area_mm2": 9.0,
                        "bbox": {"min": [0, 0, 0], "max": [1, 1, 1]}})
    assert size_differences(measured, dict(measured, volume=0.0)) == []
    assert size_differences(measured, dict(measured, volume=5.0))
