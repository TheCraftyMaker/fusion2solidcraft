import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.picks import Unresolved
from scfakes import FakeSession
from scshapes import Box, box_mm, box_topology
from pattern_support import along, bodymap, context, length, mapped, number, one_step, path, path_curves

COMMAND = "solid.pattern.path"
ELEMENTS = along([0, 20, 40])
REFS = {0: (17, {"c0": "s1", "c1": "s2", "c2": "s3"})}
BASE = {"name": "Pattern1", "bodies": ["Body1"], "path_sketch": 17, "path": ["s1"], "count": "3", "distance": "40 mm"}


def run(make_bundle, feature, **fields):
    fields.setdefault("sketch_refs", REFS)
    return one_step(context(make_bundle, feature, **fields), "PathPattern", COMMAND)


def refused(make_bundle, feature, **fields):
    fields.setdefault("sketch_refs", REFS)
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), "PathPattern")
    return str(err.value)


def test_extent_gives_distance(make_bundle):
    assert run(make_bundle, path(ELEMENTS)) == BASE


def test_spacing_gives_spacing(make_bundle):
    params = run(make_bundle, path(ELEMENTS, distance_type="Spacing", distance=length(20)))
    assert params["spacing"] == "20 mm" and "distance" not in params


def test_curves_of_one_sketch_go_in_order(make_bundle):
    params = run(make_bundle, path(ELEMENTS, curves=path_curves(0, ["c2", "c0", "c1"])))
    assert (params["path_sketch"], params["path"]) == (17, ["s3", "s1", "s2"])


def test_start_point_and_orientation(make_bundle):
    params = run(make_bundle, path(ELEMENTS, start_point=0.25, along_path=True))
    assert (params["start_fraction"], params["orientation"]) == (0.25, "path") and "flip" not in params


def test_flipped_start_point_counts_from_the_end_of_the_path(make_bundle):
    params = run(make_bundle, path(ELEMENTS, start_point=0.75, flip=True))
    assert (params["start_fraction"], params["flip"]) == (0.25, True)


def test_flip_from_the_end_has_no_start_fraction(make_bundle):
    params = run(make_bundle, path(ELEMENTS, start_point=1.0, flip=True))
    assert params["flip"] is True and "start_fraction" not in params


def test_default_options_are_not_sent(make_bundle):
    params = run(make_bundle, path(ELEMENTS))
    assert not {"start_fraction", "flip", "orientation", "skip"} & set(params)


def test_suppressed_instances_are_skipped_by_their_place(make_bundle):
    assert run(make_bundle, path(along([0, 20, 40], suppressed=[1])))["skip"] == [2]


def test_edges_of_a_body_give_body_and_points(make_bundle):
    box = Box(0, 0, 0, 20, 10, 5)
    session = FakeSession({"Body1": box_mm(box)}, {"Body1": box_topology("Body1", box)})
    edges = [{"kind": "edge", "body_token": "t1", "point_cm": [1.0, 0.0, 0.0], "curve": "Line3DCurveType",
              "length_cm": 2.0, "role": "path"}]
    params = run(make_bundle, path(ELEMENTS, curves=edges), session=session)
    assert (params["path_body"], params["path_edges"]) == ("Body1", [[10.0, 0.0, 0.0]])
    assert "path_sketch" not in params and "path" not in params


def test_an_edge_that_does_not_resolve_is_unresolved(make_bundle):
    session = FakeSession({"Body1": box_mm(Box(0, 0, 0, 20, 10, 5))}, {"Body1": box_topology("Body1", Box(0, 0, 0, 20, 10, 5))})
    edges = [{"kind": "edge", "body_token": "t1", "point_cm": [50.0, 50.0, 50.0], "curve": "Line3DCurveType",
              "length_cm": 1.0, "role": "path"}]
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, path(ELEMENTS, curves=edges), session=session), "PathPattern")


def test_symmetric_does_not_map(make_bundle):
    assert "symmetric" in refused(make_bundle, path(ELEMENTS, symmetric=True))


@pytest.mark.parametrize("kind", ["Spacing", "Extent"])
@pytest.mark.parametrize("expression", ["0 mm", "5 mm - 5 mm"])
def test_a_distance_of_zero_does_not_map(make_bundle, kind, expression):
    zero = {"expression": expression, "value": 0.0, "name": "Distance"}
    assert "distance of 0" in refused(make_bundle, path(along([0, 0, 0]), distance_type=kind, distance=zero))


def test_curves_of_two_sketches_do_not_map(make_bundle):
    curves = path_curves(0, ["c0"]) + path_curves(1, ["c0"])
    assert "one sketch" in refused(make_bundle, path(ELEMENTS, curves=curves))


def test_curves_and_edges_together_do_not_map(make_bundle):
    curves = path_curves() + [{"kind": "edge", "body_token": "t1", "point_cm": [0, 0, 0], "role": "path"}]
    assert "edges" in refused(make_bundle, path(ELEMENTS, curves=curves))


def test_a_sketch_that_did_not_build_does_not_map(make_bundle):
    assert "sketch" in refused(make_bundle, path(ELEMENTS), sketch_refs={})


def test_a_curve_without_a_solidcraft_id_does_not_map(make_bundle):
    assert "c9" in refused(make_bundle, path(ELEMENTS, curves=path_curves(0, ["c9"])))


def test_edges_of_two_bodies_do_not_map(make_bundle):
    edges = [{"kind": "edge", "body_token": "t1", "role": "path"}, {"kind": "edge", "body_token": "t2", "role": "path"}]
    assert "one body" in refused(make_bundle, path(ELEMENTS, curves=edges), bodies=bodymap("t1", "t2"))


@pytest.mark.parametrize("field", ["path", "quantity", "distance", "distance_type"])
def test_missing_record_data_does_not_map(make_bundle, field):
    refused(make_bundle, path(ELEMENTS, **{field: None}))


def test_missing_elements_do_not_map(make_bundle):
    feature = path(ELEMENTS)
    feature["properties"]["elements"] = None
    assert "elements" in refused(make_bundle, feature)


def test_quantity_that_differs_from_the_elements_does_not_map(make_bundle):
    assert "quantity 4" in refused(make_bundle, path(ELEMENTS, quantity=number(4)))


def test_an_empty_path_does_not_map(make_bundle):
    refused(make_bundle, path(ELEMENTS, path=[]))


def test_unknown_distance_type_does_not_map(make_bundle):
    assert "distance type" in refused(make_bundle, path(ELEMENTS, distance_type=5))


def test_new_bodies_are_named_as_in_fusion(make_bundle):
    from scshapes import box_cm

    result = [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1)), box_cm("t3", "Body3", Box(0, 0, 0, 2, 1, 1))]
    assert run(make_bundle, path(ELEMENTS), result=result)["body_names"] == ["Body2", "Body3"]


def test_count_follows_the_quantity(make_bundle):
    assert run(make_bundle, path(along([0, 10, 20, 30, 40]), quantity=number(5)))["count"] == "5"
