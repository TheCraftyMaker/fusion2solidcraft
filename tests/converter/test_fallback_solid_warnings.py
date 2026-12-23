"""What the fallback makes of SolidCraft's warnings about the solids of a STEP import."""

import pytest

from fusion2solidcraft.fallback import apply_fallback
from fallback_support import loss, run, setup
from scshapes import Box, box_cm, box_mm

WHOLE, FAR = Box(0, 0, 0, 30, 10, 5), Box(100, 0, 0, 105, 5, 5)
NO_LOOP = "face #27: not supported yet: a face without an edge loop"
SKIPPED = f"solid 'Body7': not imported: the solid's only face, #27, cannot be made: {NO_LOOP}"
UNNAMED = "solid #354: not imported: shell #353 has no faces"
SURFACES = [f"solid 'Body7': imported as surfaces: {NO_LOOP}", f"solid 'Body7': left out: {NO_LOOP}"]
WHOLE_SOLIDS = [
    "solid 'Body7': the file states a tolerance of 0.01 mm, but the part has edges as short as 3.794e-3 mm: read at 9.486e-4 mm",
    "solid 'Body7': 1 edges lie off their faces' surfaces by more than 0.01 mm: their tolerances are the gaps they have",
    "solid 'left out: not imported: x': 1 edges lie off their faces' surfaces by more than 0.01 mm",
    "solid 'Body7': needs repair before it can be modelled: SMLib's check fails it: 1 failed tests: SmEdge::Test #7 Bad Edge Length",
]


@pytest.mark.parametrize("skipped", [SKIPPED, UNNAMED], ids=["named", "unnamed"])
def test_the_loss_names_only_the_skipped_solid(make_bundle, skipped):
    result = [box_cm("tc", "C", FAR), box_cm("ta", "A", WHOLE)]
    ctx, session, _ = run(make_bundle, result, [WHOLE], [*WHOLE_SOLIDS, skipped])
    assert sorted(session.bodies) == ["A", "Other"]
    assert skipped in ctx.losses[-1].message
    assert not any(w in ctx.losses[-1].message for w in WHOLE_SOLIDS)


@pytest.mark.parametrize("warning", WHOLE_SOLIDS)
def test_a_warning_about_a_whole_solid_is_no_loss(make_bundle, warning):
    """The two bodies have one shape, so only the order of the import can name them."""
    result = [box_cm("ta", "A", WHOLE), box_cm("tc", "C", WHOLE)]
    ctx, session, bodies = run(make_bundle, result, [WHOLE, WHOLE], [warning])
    assert sorted(session.bodies) == ["A", "C", "Other"]
    assert (bodies.sc_name("ta"), bodies.sc_name("tc")) == ("A", "C")
    assert warning not in ctx.losses[-1].message


def test_a_solid_that_comes_in_as_surfaces_keeps_its_name_and_is_reported(make_bundle):
    ctx, session, bodies = setup(make_bundle, result=[box_cm("ta", "A", WHOLE), box_cm("tc", "C", FAR)])
    session.step_bodies = {b"STEP-4": [box_mm(WHOLE), dict(box_mm(FAR, faces=5), volume_mm3=None)]}
    session.step_warnings = SURFACES
    apply_fallback(ctx, "item-4", loss())
    assert (bodies.sc_name("ta"), bodies.sc_name("tc")) == ("A", "C")
    assert all(w in ctx.losses[-1].message for w in SURFACES)
