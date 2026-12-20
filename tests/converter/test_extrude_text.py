"""A text extrude: the pick is a sketch text, and SolidCraft extrudes its text_regions."""

import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.item_component import sketch_components
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from extrude_support import context, profile_session, mapped, text_box_sketch, text_pick
from scbundles import Extent, extrude_feature, timeline_item


def text_context(make_bundle, extent=Extent(), **extra):
    feature = extrude_feature(1, "Extrude1", "NewBody", extent, picks=[text_pick()], **extra)
    ctx = context(make_bundle, feature, [], sketch=text_box_sketch())
    ctx.sketch_refs[0] = (5, {"c4": "j3"})
    return ctx


def test_text_pick_maps_to_text_regions(make_bundle):
    p = mapped(text_context(make_bundle))
    assert p["profiles"] == {"type": "text_regions", "links": ["j3"]}
    assert p["sketch"] == "Sketch1" and "exact_regions" not in p


def test_text_pick_whose_link_is_unknown_does_not_map(make_bundle):
    ctx = text_context(make_bundle)
    ctx.sketch_refs[0] = (5, {})
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "text" in err.value.reason


def test_curve_pick_that_is_not_a_text_does_not_map(make_bundle):
    ctx = text_context(make_bundle)
    ctx.feature["picks"] = [text_pick("c0")]
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "text" in err.value.reason


def test_text_pick_mixed_with_a_profile_does_not_map(make_bundle):
    ctx = text_context(make_bundle)
    ctx.feature["picks"].append({"kind": "profile", "sketch_index": 0, "point_cm": [1, 0.5, 0], "area_cm2": 2.0,
                                 "role": "profile"})
    with pytest.raises(NotMapped):
        MAPPERS["Extrude"](ctx)


def test_sketch_of_a_text_extrude_works_in_the_component_of_the_result(make_bundle):
    body = {"token": "t", "name": "Body33", "component": "Body", "faces": 1, "edges": 1, "volume_cm3": 1.0, "area_cm2": 1.0,
            "bbox_cm": [0, 0, 0, 1, 1, 1]}
    feature = extrude_feature(1, "Extrude1", "NewBody", picks=[text_pick()])
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")],
                       features={1: feature}, sketches={0: text_box_sketch()}, results={1: [body]})
    assert sketch_components(load_bundle(path)) == {0: "Body"}


def test_text_extrude_keeps_the_distances_and_adds_no_direction(make_bundle):
    """Item 210 of the police design: the text sketch is built turned over, so its normal is the one that Fusion extrudes
    along, and the distances 9.6 and -8.4 mm on two sides need no direction."""
    two = Extent("TwoSides", ("9.6 mm", 0.96), ("-8.4 mm", -0.84))
    p = mapped(text_context(make_bundle, two))
    assert p["distance"] == "9.6 mm" and p["distance2"] == "-8.4 mm" and "direction" not in p


def letter(token, name, x0, x1):
    return {"token": token, "name": name, "component": "Body", "faces": 6, "edges": 12, "volume_cm3": 0.001, "area_cm2": 0.1,
            "bbox_cm": [x0, 0.0, 0.0, x1, 1.0, 1.0]}


def test_new_bodies_of_a_text_are_named_left_to_right(make_bundle):
    """SolidCraft numbers the letters along the text, and Fusion names them in another order. The names go to the
    SolidCraft bodies in the order of the Fusion bodies along the text."""
    letters = [letter("tB", "Body34", 3.0, 3.5), letter("tA", "Body38", 1.0, 1.5), letter("tC", "Body35", 2.0, 2.5)]
    feature = extrude_feature(1, "Extrude1", "NewBody", picks=[text_pick()])
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")],
                       features={1: feature}, sketches={0: text_box_sketch()}, results={1: letters})
    ctx = feature_context(load_bundle(path), 1, sketches={0: "Sketch1"}, session=profile_session())
    ctx.sketch_refs[0] = (5, {"c4": "j1"})
    assert mapped(ctx)["body_names"] == ["Body38", "Body35", "Body34"]
    assert ctx.bodies.sc_name("tA") == "Body38"
