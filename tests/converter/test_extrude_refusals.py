"""Extrudes whose direction or side is hard to tell: the start offset, turned sketches, sketches that face opposite ways, and
records that lack a field."""
import pytest

from extrude_support import (UP, angle, from_start, plane_pick, refused, steps, text_box_sketch, thin, to_extent)
from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scbundles import Extent, extrude_feature, profile_pick, rect_sketch, timeline_item
from scfakes import FakeSession

OFFSET_2CM = {"type": "OffsetStartDefinition", "offset": {"expression": "20 mm", "value": 2.0}}


def two_to_sides(picks, one):
    return extrude_feature(1, "Extrude1", extent=Extent("TwoSides", two=("3 mm", 0.3)), extent_one=one,
                           taper_angle_two=angle(0), picks=picks)


def test_the_to_offset_sign_is_measured_from_the_start_of_the_extrude(make_bundle):
    """The start lies at z=2 cm, above the target at z=1 cm that looks up, so the extrusion runs down and a positive
    Fusion offset stops short."""
    feature = extrude_feature(1, "Extrude1", extent_one=to_extent([0, 0, 1.0], UP, 0.2), start_extent=OFFSET_2CM,
                              picks=[profile_pick(), plane_pick()])
    assert steps(make_bundle, feature)[0]["params"]["to_offset"] == "-(2 mm)"


def test_a_two_sided_to_extent_onto_a_curved_face_uses_the_point_of_the_pick(make_bundle):
    curved = {"type": "ToEntityExtentDefinition", "offset": {"expression": "0 mm", "value": 0.0},
              "is_chained": False, "is_minimum_solution": True}
    target = {"kind": "vertex", "role": "to", "point_cm": [0.0, 0.0, -2.0]}
    feature = two_to_sides([profile_pick(), target], curved)
    assert steps(make_bundle, feature)[0]["params"]["direction"] == "negative"


def test_a_two_sided_taper_of_a_surface_is_refused(make_bundle):
    feature = extrude_feature(1, "Extrude1", is_solid=False, extent=Extent("TwoSides", two=("3 mm", 0.3)),
                              taper_angle_one=angle(5), taper_angle_two=angle(0))
    assert "taper" in refused(make_bundle, feature)


def test_a_from_offset_on_a_sketch_that_is_built_turned_over_changes_sign(make_bundle):
    feature = extrude_feature(1, "Extrude1", start_extent=from_start(UP, 0.2), picks=[profile_pick(), plane_pick("from")])
    session = FakeSession()
    session.profiles["Sketch1"] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, -5.0]}]
    out = steps(make_bundle, feature, sketch=text_box_sketch(), session=session)
    assert out[0]["params"]["start_offset"] == "-(2 mm)"


@pytest.mark.parametrize("change, word", [
    ({"is_thin_extrude": True, "thin_wall_location_one": None}, "export the design again"),
    ({"start_extent": {"type": "FromEntityStartDefinition"}}, "export the design again"),
])
def test_an_old_record_asks_for_a_new_export(make_bundle, change, word):
    base = thin() if "is_thin_extrude" in change else {}
    assert word in refused(make_bundle, extrude_feature(1, "Extrude1", **dict(base, **change)))


def two_sketch_context(make_bundle, feature, second):
    session = FakeSession()
    for name in ("Sketch1", "Sketch2"):
        session.profiles[name] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Sketch2", "Sketch"),
                        timeline_item(2, "Extrude1", "Extrude")], features={2: feature},
                       sketches={0: rect_sketch(0), 1: second})
    refs = {0: (7, {"l0": "c1"}), 1: (8, {"l0": "c1"})}
    return feature_context(load_bundle(path), 2, sketches={0: "Sketch1", 1: "Sketch2"}, sketch_refs=refs, session=session)


def both(**extra):
    picks = [profile_pick(0), profile_pick(1),
             {"kind": "body", "role": "participant", "token": "t0", "name": "Body1", "component": "Body"}]
    return extrude_feature(2, "Extrude1", "Cut", picks=picks, **extra)


def test_sketches_that_face_opposite_ways_are_refused(make_bundle):
    second = rect_sketch(1, "Sketch2")
    second["transform"] = list(second["transform"])
    for i in (1, 2, 5, 6, 9, 10):
        second["transform"][i] = -second["transform"][i]
    ctx = two_sketch_context(make_bundle, both(), second)
    ctx.bodies.bind("t0", "Body1", "Body")
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "opposite" in err.value.reason


def test_a_one_sided_thin_wall_on_open_curves_of_two_sketches_is_refused(make_bundle):
    picks = [{"kind": "sketch_curve", "sketch_index": i, "curve_id": "l0", "point": [1.0, 0.0, 0.0], "role": "profile"}
             for i in (0, 1)]
    picks.append({"kind": "body", "role": "participant", "token": "t0", "name": "Body1", "component": "Body"})
    feature = extrude_feature(2, "Extrude1", "Cut", picks=picks, **thin("Side1"))
    ctx = two_sketch_context(make_bundle, feature, rect_sketch(1, "Sketch2"))
    ctx.bodies.bind("t0", "Body1", "Body")
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "several sketches" in err.value.reason
