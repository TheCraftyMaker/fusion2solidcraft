import pytest

from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.picks import Unresolved
from scshapes import Box, box_cm
from scbundles import extrude_feature, profile_pick
from extrude_support import context, mapped, participant


@pytest.mark.parametrize("operation, op", [("Join", "join"), ("Cut", "cut"), ("Intersect", "intersect")])
def test_participants_are_the_targets(make_bundle, operation, op):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    bodies.bind("t2", "Lid")
    bodies.bind("t3", "Other")
    feature = extrude_feature(1, "Extrude1", operation, picks=[profile_pick(), participant("t2", "Lid"), participant("t1", "Plate")])
    p = mapped(context(make_bundle, feature, [], bodies=bodies))
    assert p["operation"] == op and p["targets"] == ["Lid", "Plate"]


def test_participant_not_in_solidcraft_is_unresolved(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", "Cut", picks=[profile_pick(), participant("t1", "Plate"), participant("gone", "Ghost")])
    with pytest.raises(Unresolved):
        MAPPERS["Extrude"](context(make_bundle, feature, [], bodies=bodies))


@pytest.mark.parametrize("operation", ["Join", "Cut", "Intersect"])
def test_without_participants_every_touched_body_takes_part(make_bundle, operation):
    """Fusion's default participants are the bodies the extrude touches; SolidCraft's all_bodies_touched is the same."""
    p = mapped(context(make_bundle, extrude_feature(1, "Extrude1", operation), []))
    assert p["all_bodies_touched"] is True and "targets" not in p


def test_participants_replace_all_bodies_touched(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", "Cut", picks=[profile_pick(), participant("t1", "Plate")])
    p = mapped(context(make_bundle, feature, [], bodies=bodies))
    assert p["targets"] == ["Plate"] and "all_bodies_touched" not in p


def test_new_body_ignores_participants(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", picks=[profile_pick(), participant("t1", "Plate")])
    p = mapped(context(make_bundle, feature, [box_cm("t9", "Body2", Box(0, 0, 0, 1, 1, 1))], bodies=bodies))
    assert "targets" not in p and "all_bodies_touched" not in p


@pytest.mark.parametrize("extra", [{"read_errors": ["picks participant: RuntimeError"]},
                                   {"unreadable_picks": ["ConstructionPlane"]}])
@pytest.mark.parametrize("operation", ["Join", "Cut", "Intersect", "NewBody"])
def test_an_extrude_whose_selection_was_not_read_completely_does_not_map(make_bundle, operation, extra):
    """A failed read of participantBodies must not turn into all_bodies_touched."""
    feature = extrude_feature(1, "Extrude1", operation, **extra)
    with pytest.raises(NotMapped, match="could not read|does not record") as err:
        MAPPERS["Extrude"](context(make_bundle, feature, []))
    assert err.value.suggestion
