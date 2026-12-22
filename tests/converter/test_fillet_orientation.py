"""A fillet has two sides, and SolidCraft can put them the other way round: the mapper decides by shape."""

import pytest

from face_ops_support import context, fillet_feature
from fillet_support import ASYMMETRIC, CHORD, ONE_EDGE, VARIABLE, one_step, probe_context
from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS


def test_variable_radii_are_swapped_when_fusion_has_the_start_radius_at_the_other_end(make_bundle):
    p = one_step(make_bundle, dict(VARIABLE, mid_points=[]), fusion_shape="3 mm>1 mm")
    assert (p["radius"], p["radius2"]) == ("3 mm", "1 mm")


@pytest.mark.parametrize("recorded, fusion_shape, flip", [(False, "F", True), (True, "P", False)])
def test_the_flip_follows_fusions_result_when_the_recorded_flag_gives_another_shape(make_bundle, recorded,
                                                                                   fusion_shape, flip):
    """Two swapped distances leave the volume, the area and the counts as they were."""
    assert one_step(make_bundle, dict(ASYMMETRIC, is_flipped=recorded), fusion_shape=fusion_shape)["flip"] is flip


@pytest.mark.parametrize("record_set", [ASYMMETRIC, dict(VARIABLE, mid_points=[])])
def test_no_orientation_that_gives_fusions_shape_is_not_mapped(make_bundle, record_set):
    ctx = probe_context(make_bundle, fillet_feature([record_set], ONE_EDGE), "nothing")
    with pytest.raises(NotMapped, match="shape"):
        MAPPERS["Fillet"](ctx)
    assert ctx.session.bodies == {"Body1": {"shape": ""}}


def test_an_asymmetric_fillet_without_fusions_result_is_not_mapped(make_bundle):
    with pytest.raises(NotMapped, match="Fusion result"):
        MAPPERS["Fillet"](context(make_bundle, fillet_feature([ASYMMETRIC], ONE_EDGE)))


def test_a_refused_orientation_keeps_the_recorded_step(make_bundle):
    """The batch of the conversion then reports what SolidCraft says."""
    ctx = probe_context(make_bundle, fillet_feature([ASYMMETRIC], ONE_EDGE), "F")
    ctx.session.fail["solid.fillet"] = lambda step: True
    (step,) = MAPPERS["Fillet"](ctx)
    assert step["params"]["flip"] is True


def test_a_chord_fillet_does_not_probe(make_bundle):
    ctx = probe_context(make_bundle, fillet_feature([CHORD], ONE_EDGE), "")
    MAPPERS["Fillet"](ctx)
    assert not ctx.session.calls("checkpoint") and not ctx.session.calls("batch")


def test_a_probed_fillet_marks_its_shape_as_proven(make_bundle):
    ctx = probe_context(make_bundle, fillet_feature([ASYMMETRIC], ONE_EDGE), "F")
    MAPPERS["Fillet"](ctx)
    assert ctx.shape_proven


def test_a_fillet_without_a_matching_orientation_is_not_marked_as_proven(make_bundle):
    ctx = probe_context(make_bundle, fillet_feature([ASYMMETRIC], ONE_EDGE), "F")
    ctx.session.fail["solid.fillet"] = lambda step: True
    MAPPERS["Fillet"](ctx)
    assert not ctx.shape_proven


def test_a_chord_fillet_is_not_marked_as_proven(make_bundle):
    ctx = probe_context(make_bundle, fillet_feature([CHORD], ONE_EDGE), "")
    MAPPERS["Fillet"](ctx)
    assert not ctx.shape_proven
