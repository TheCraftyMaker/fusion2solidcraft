"""The extrude into a new component, and with profiles of several sketches or a text with profiles."""
import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scbundles import extrude_feature, profile_pick, rect_sketch, timeline_item
from scfakes import FakeSession
from scshapes import Box, box_cm
from extrude_support import BOX, bodies, participant, refused, steps, text_box_sketch, text_pick


# new component

def test_a_new_component_extrude_makes_a_new_body_in_the_component_of_the_result(make_bundle):
    session = FakeSession()
    session.profiles["Sketch1"] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]
    session.components = ["Component1"]
    result = [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1), component="Component1")]
    p = steps(make_bundle, extrude_feature(1, "Extrude1", "NewComponent"), result, session=session)[0]["params"]
    assert (p["operation"], p["body_name"]) == ("new", "Body1")


def test_a_new_component_extrude_without_that_component_is_refused(make_bundle):
    result = [box_cm("t1", "Body1", Box(0, 0, 0, 1, 1, 1), component="Component1")]
    assert "Component1" in refused(make_bundle, extrude_feature(1, "Extrude1", "NewComponent"), result)


# profiles of two sketches, and a text with profiles

def two_sketches(make_bundle, feature, result):
    session = FakeSession()
    session.profiles["Sketch1"] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]
    session.profiles["Sketch2"] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [110.0, 5.0]}]
    second = rect_sketch(1, "Sketch2")
    for curve in second["curves"]:
        for end in ("start", "end"):
            curve["geometry"][end] = [curve["geometry"][end][0] + 10] + curve["geometry"][end][1:]
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Sketch2", "Sketch"),
                        timeline_item(2, feature["name"], "Extrude")], features={2: feature},
                       sketches={0: rect_sketch(0), 1: second}, results={2: result})
    ctx = feature_context(load_bundle(path), 2, sketches={0: "Sketch1", 1: "Sketch2"}, session=session,
                          bodies=bodies() if feature["properties"]["operation"] != "NewBody" else BodyMap())
    return MAPPERS["Extrude"](ctx)


def both_sketches(operation, **extra):
    picks = [profile_pick(0), profile_pick(1, (11.0, 0.5, 0.0))]
    if operation != "NewBody":
        picks.append(participant("t0", "Body1"))
    return extrude_feature(2, "Extrude1", operation, picks=picks, **extra)


def test_a_cut_of_two_sketches_is_one_cut_for_each(make_bundle):
    out = two_sketches(make_bundle, both_sketches("Cut"), [box_cm("t0", "Body1", Box(0, 0, 0, 120, 10, 10))])
    assert [(s["params"]["name"], s["params"]["sketch"], s["params"]["operation"]) for s in out] == [
        ("Extrude1", "Sketch1", "cut"), ("Extrude1 (2)", "Sketch2", "cut")]


def test_new_bodies_of_two_sketches_get_the_names_of_the_bodies_over_their_profiles(make_bundle):
    result = [box_cm("t2", "Body2", Box(100, 0, 0, 120, 10, 10)), box_cm("t1", "Body1", Box(0, 0, 0, 20, 10, 10))]
    out = two_sketches(make_bundle, both_sketches("NewBody"), result)
    assert [(s["params"]["sketch"], s["params"]["body_name"]) for s in out] == [("Sketch1", "Body1"), ("Sketch2", "Body2")]


def test_a_new_body_that_spans_both_sketches_is_refused(make_bundle):
    with pytest.raises(NotMapped) as err:
        two_sketches(make_bundle, both_sketches("NewBody"), [box_cm("t1", "Body1", Box(0, 0, 0, 120, 10, 10))])
    assert "sketch" in err.value.reason


def test_an_intersect_of_two_sketches_is_refused(make_bundle):
    with pytest.raises(NotMapped) as err:
        two_sketches(make_bundle, both_sketches("Intersect"), BOX)
    assert "intersect" in err.value.reason


def mixed(make_bundle, operation):
    sketch = text_box_sketch()
    session = FakeSession()
    session.profiles["Sketch1"] = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}]
    picks = [profile_pick(), text_pick(), participant("t0", "Body1")]
    feature = extrude_feature(1, "Extrude1", operation, picks=picks)
    return steps(make_bundle, feature, [box_cm("t0", "Body1", Box(0, 0, 0, 1, 1, 1))], sketch=sketch,
                 session=session, sketch_refs={0: (7, {"c4": "c9"})},
                 bodies=bodies() if operation != "NewBody" else BodyMap())


@pytest.mark.parametrize("operation", ["Cut", "Join"])
def test_a_text_and_a_profile_are_one_extrude_each(make_bundle, operation):
    out = mixed(make_bundle, operation)
    assert [s["params"]["name"] for s in out] == ["Extrude1", "Extrude1 (2)"]
    profiles = [s["params"]["profiles"] for s in out]
    assert {"type": "text_regions", "links": ["c9"]} in profiles and [0] in profiles
    assert all(s["params"]["operation"] == operation.lower() for s in out)


@pytest.mark.parametrize("operation", ["NewBody", "Intersect"])
def test_a_text_and_a_profile_of_a_new_body_or_intersect_are_refused(make_bundle, operation):
    with pytest.raises(NotMapped):
        mixed(make_bundle, operation)
