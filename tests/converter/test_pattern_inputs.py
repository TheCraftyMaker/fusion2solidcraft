import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.picks import Unresolved
from pattern_support import (along, body_pick, bodymap, circular, context, feature_pick, mapped, mirror, path, rectangular,
                             turns)

MAKERS = {
    "RectangularPattern": lambda **kw: rectangular(along([0, 10, 20]), **kw),
    "CircularPattern": lambda **kw: circular(turns([0, 120, 240]), **kw),
    "PathPattern": lambda **kw: path(along([0, 20, 40]), **kw),
}


def refused(make_bundle, kind, feature, **fields):
    fields.setdefault("sketch_refs", {0: (1, {"c0": "s1"})})
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), kind)
    return str(err.value)


@pytest.mark.parametrize("kind", MAKERS)
def test_features_are_copied_by_their_ids_as_text(make_bundle, kind):
    feature = MAKERS[kind](entity="Features", picks=[feature_pick(0), feature_pick(2, "Fillet1")])
    ctx = context(make_bundle, feature, built={0: [3], 2: [5, 6]}, sketch_refs={0: (1, {"c0": "s1"})})
    steps = mapped(ctx, kind)
    assert steps[0]["params"]["features"] == ["3", "5", "6"]
    assert "bodies" not in steps[0]["params"]


@pytest.mark.parametrize("kind", MAKERS)
def test_a_feature_that_did_not_convert_does_not_map(make_bundle, kind):
    feature = MAKERS[kind](entity="Features", picks=[feature_pick(0), feature_pick(2, "Fillet1")])
    message = refused(make_bundle, kind, feature, built={0: [3]})
    assert "the input feature Fillet1 did not convert, so SolidCraft has no feature to copy" in message


@pytest.mark.parametrize("kind", MAKERS)
def test_a_feature_that_built_nothing_does_not_map(make_bundle, kind):
    feature = MAKERS[kind](entity="Features", picks=[feature_pick(0)])
    assert "did not convert" in refused(make_bundle, kind, feature, built={0: []})


@pytest.mark.parametrize("kind", MAKERS)
def test_no_feature_picks_do_not_map(make_bundle, kind):
    refused(make_bundle, kind, MAKERS[kind](entity="Features", picks=[]))


@pytest.mark.parametrize("kind", MAKERS)
def test_bodies_resolve_by_token(make_bundle, kind):
    feature = MAKERS[kind](picks=[body_pick("t1", "Body1"), body_pick("t2", "Body2")])
    ctx = context(make_bundle, feature, bodies=bodymap("t1", "t2"), sketch_refs={0: (1, {"c0": "s1"})})
    assert mapped(ctx, kind)[0]["params"]["bodies"] == ["Body1", "Body2"]


@pytest.mark.parametrize("kind", MAKERS)
def test_a_body_that_is_not_in_solidcraft_is_unresolved(make_bundle, kind):
    ctx = context(make_bundle, MAKERS[kind](picks=[body_pick("t9", "Body9")]), sketch_refs={0: (1, {"c0": "s1"})})
    with pytest.raises(Unresolved):
        mapped(ctx, kind)


@pytest.mark.parametrize("kind", MAKERS)
def test_no_body_picks_do_not_map(make_bundle, kind):
    refused(make_bundle, kind, MAKERS[kind](picks=[]))


@pytest.mark.parametrize("kind", MAKERS)
def test_picks_of_another_kind_than_the_entity_type_do_not_map(make_bundle, kind):
    refused(make_bundle, kind, MAKERS[kind](picks=[feature_pick(0)]), built={0: [3]})


@pytest.mark.parametrize("kind", MAKERS)
@pytest.mark.parametrize("entity, word", [("Faces", "faces"), ("Occurrences", "occurrences"),
                                          ("ConstructionGeometry", "construction"), (None, "entity"),
                                          (9, "entity type")])
def test_other_entity_types_do_not_map(make_bundle, kind, entity, word):
    assert word in refused(make_bundle, kind, MAKERS[kind](entity=entity))


@pytest.mark.parametrize("kind", MAKERS)
def test_unknown_compute_option_does_not_map(make_bundle, kind):
    feature = MAKERS[kind]()
    feature["properties"]["compute_option"] = 4
    assert "compute option" in refused(make_bundle, kind, feature)


@pytest.mark.parametrize("kind", MAKERS)
def test_unreadable_picks_do_not_map(make_bundle, kind):
    feature = MAKERS[kind]()
    feature["properties"]["unreadable_picks"] = ["Sketch"]
    assert "Sketch" in refused(make_bundle, kind, feature)


@pytest.mark.parametrize("kind", MAKERS)
@pytest.mark.parametrize("suppressed, named", [(False, True), (True, False)])
def test_a_suppressed_pattern_names_no_bodies(make_bundle, kind, suppressed, named):
    from scshapes import Box, box_cm

    result = [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1)), box_cm("t3", "Body3", Box(0, 0, 0, 2, 1, 1))]
    ctx = context(make_bundle, MAKERS[kind](), result=result, suppressed=suppressed, sketch_refs={0: (1, {"c0": "s1"})})
    assert ("body_names" in mapped(ctx, kind)[0]["params"]) is named


def test_mirror_of_other_entity_types_does_not_map(make_bundle):
    for entity in ("Occurrences", "ConstructionGeometry", None):
        refused(make_bundle, "Mirror", mirror(entity=entity))


def test_registered_by_timeline_type():
    from fusion2solidcraft.mappers import mapper_for

    for kind in ("RectangularPattern", "CircularPattern", "PathPattern", "Mirror"):
        assert mapper_for(kind + "Feature") is mapper_for(kind) is not None
