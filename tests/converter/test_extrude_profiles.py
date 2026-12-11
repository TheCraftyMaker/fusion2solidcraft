import pytest

from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.picks import Unresolved
from scshapes import Box, box_topology
from scbundles import extrude_feature, profile_pick, rect_sketch
from extrude_support import context, mapped, profile_session


def test_extrude_without_profile_does_not_map(make_bundle):
    feature = extrude_feature(1, "Extrude1")
    feature["picks"] = []
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert "profile" in err.value.reason


def test_extrude_on_a_sketch_that_failed(make_bundle):
    ctx = context(make_bundle, extrude_feature(1, "Extrude1"), [])
    ctx.sketches[0] = None
    with pytest.raises(NotMapped) as err:
        MAPPERS["Extrude"](ctx)
    assert "sketch" in err.value.reason


def test_profile_point_goes_through_the_sketch_transform(make_bundle):
    """A sketch on a plane at z = 3 cm whose x axis is world +Y and y axis world -X, moved to world (1, 2, 3) cm."""
    sketch = rect_sketch(0)
    sketch["transform"] = [0, -1, 0, 1, 1, 0, 0, 2, 0, 0, 1, 3, 0, 0, 0, 1]
    profiles = [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]},
                {"index": 1, "area_mm2": 200.0, "centroid_sketch": [40.0, 5.0]}]
    # Sketch (4, 0.5) cm lies at world (1 - 0.5, 2 + 4, 3) cm.
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(0.5, 6.0, 3.0))])
    p = mapped(context(make_bundle, feature, [], session=profile_session(profiles), sketch=sketch))
    assert p["profiles"] == [1]


def test_profile_concave_region_chosen_by_area(make_bundle):
    """The centroid of an L region lies outside it: with no centroid match, the one region of that area is taken."""
    profiles = [{"index": 0, "area_mm2": 75.0, "centroid_sketch": [3.0, 3.0]},
                {"index": 1, "area_mm2": 125.0, "centroid_sketch": [12.0, 6.0]}]
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(0.9, 0.2, 0.0), area=1.25)])
    assert mapped(context(make_bundle, feature, [], session=profile_session(profiles)))["profiles"] == [1]


def test_profile_ambiguous_area_is_unresolved(make_bundle):
    profiles = [{"index": 0, "area_mm2": 100.0, "centroid_sketch": [5.0, 5.0]},
                {"index": 1, "area_mm2": 100.0, "centroid_sketch": [15.0, 5.0]}]
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(1.0, 0.9, 0.0), area=1.0)])
    with pytest.raises(Unresolved):
        MAPPERS["Extrude"](context(make_bundle, feature, [], session=profile_session(profiles)))


def test_profile_area_mismatch_is_unresolved(make_bundle):
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(area=2.1)])
    with pytest.raises(Unresolved) as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert "area" in err.value.reason


def test_several_profiles_of_one_sketch(make_bundle):
    profiles = [{"index": 0, "area_mm2": 100.0, "centroid_sketch": [5.0, 5.0]},
                {"index": 1, "area_mm2": 100.0, "centroid_sketch": [15.0, 5.0]}]
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(point=(0.5, 0.5, 0.0), area=1.0)])
    feature["picks"].append(dict(feature["picks"][0], point_cm=[1.5, 0.5, 0.0]))
    assert mapped(context(make_bundle, feature, [], session=profile_session(profiles)))["profiles"] == [0, 1]


def test_body_face_as_profile(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", "Join")
    feature["picks"] = [{"kind": "face", "role": "profile", "body_token": "t1", "point_cm": [1.0, 0.5, 0.5],
                         "surface": "Plane", "area_cm2": 2.0}]
    ctx = context(make_bundle, feature, [], bodies=bodies)
    ctx.session.topo["Plate"] = box_topology("Plate", Box(0, 0, 0, 20, 10, 5))
    p = mapped(ctx)
    assert p["faces"] == [[10.0, 5.0, 5.0]] and "sketch" not in p
