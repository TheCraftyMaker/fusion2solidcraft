"""A Join extrude of several profiles: a profile that touches no target becomes a body of its own, as in Fusion.

The fake session counts the shells of the body Plate. A join of a profile that is not in TOUCHING adds a shell, as
SolidCraft keeps such a piece inside the target.
"""

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.mappers import MAPPERS
from scbundles import extrude_feature, profile_pick
from extrude_support import context, participant, profile_session

PROFILES = [{"index": i, "area_mm2": 100.0, "centroid_sketch": [5.0 + 10 * i, 5.0]} for i in range(3)]
PICKS = [profile_pick(point=(0.5 + i, 0.5, 0.0), area=1.0) for i in range(3)]


def plate_session(touching, meets=()):
    """A session whose body Plate is one shell. A join of the profiles in `touching` leaves it so. A profile in `meets`
    (pairs) that meets a chosen profile which reaches Plate leaves it so too; any other profile adds a shell. A new-body
    extrude adds a body."""
    session = profile_session(PROFILES)
    session.bodies["Plate"] = {"kernel": {"shells": 1}}

    def extrude(fake, params):
        if params["operation"] == "join":
            chosen = set(params["profiles"])
            reached = chosen & set(touching)
            grown = True
            while grown:
                more = {a for a, b in meets if b in reached} | {b for a, b in meets if a in reached}
                grown = bool((more & chosen) - reached)
                reached |= more & chosen
            fake.bodies["Plate"]["kernel"]["shells"] += len(chosen - reached)
        else:
            fake.bodies["Body%d" % (len(fake.bodies) + 1)] = {"kernel": {"shells": 1}}
        return {}

    session.effects["solid.extrude"] = extrude
    return session


def join_context(make_bundle, session, result=None, picks=None):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    feature = extrude_feature(1, "Extrude1", "Join", picks=(picks or PICKS) + [participant("t1", "Plate")])
    return context(make_bundle, feature, result or [], bodies=bodies, session=session)


def steps(ctx):
    return MAPPERS["Extrude"](ctx)


def test_a_profile_that_touches_nothing_becomes_a_new_body(make_bundle):
    ctx = join_context(make_bundle, plate_session(touching={0, 2}))
    joined, split = steps(ctx)
    assert (joined["command"], joined["params"]["operation"], joined["params"]["profiles"]) == ("solid.extrude", "join", [0, 2])
    assert joined["params"]["targets"] == ["Plate"] and joined["params"]["name"] == "Extrude1"
    assert split["command"] == "solid.extrude"
    assert split["params"]["operation"] == "new" and split["params"]["profiles"] == [1]
    assert "targets" not in split["params"] and "all_bodies_touched" not in split["params"]
    assert split["params"]["name"] == "Extrude1 (2)"
    assert split["params"]["sketch"] == joined["params"]["sketch"] and split["params"]["distance"] == joined["params"]["distance"]


def test_each_profile_that_touches_nothing_gets_its_own_step(make_bundle):
    ctx = join_context(make_bundle, plate_session(touching={1}))
    result = steps(ctx)
    assert [(s["params"]["operation"], s["params"]["profiles"]) for s in result] == [
        ("join", [1]), ("new", [0]), ("new", [2])]
    assert [s["params"]["name"] for s in result] == ["Extrude1", "Extrude1 (2)", "Extrude1 (3)"]


def test_the_probe_leaves_the_design_as_it_was(make_bundle):
    session = plate_session(touching={0, 2})
    steps(join_context(make_bundle, session))
    assert session.bodies == {"Plate": {"kernel": {"shells": 1}}}
    assert [c[1] for c in session.calls("checkpoint")] == [c[1] for c in session.calls("restore")]
    assert len(session.calls("restore")) == 5


def test_a_profile_that_only_meets_a_touching_profile_stays_in_the_join(make_bundle):
    """Profile 1 lies beside profile 0, which lies on Plate: Fusion makes one tool body of the two."""
    result = steps(join_context(make_bundle, plate_session(touching={0}, meets=[(0, 1)])))
    assert [(s["params"]["operation"], s["params"]["profiles"]) for s in result] == [("join", [0, 1]), ("new", [2])]


def test_a_chain_of_meeting_profiles_stays_in_the_join(make_bundle):
    result = steps(join_context(make_bundle, plate_session(touching={0}, meets=[(0, 2), (2, 1)])))
    assert [(s["params"]["operation"], s["params"]["profiles"]) for s in result] == [("join", [0, 1, 2])]


def test_all_profiles_touching_gives_the_one_join(make_bundle):
    result = steps(join_context(make_bundle, plate_session(touching={0, 1, 2})))
    assert [(s["params"]["operation"], s["params"]["profiles"]) for s in result] == [("join", [0, 1, 2])]


def test_no_profile_touching_keeps_the_one_join(make_bundle):
    """With nothing to join to, the extrude stays as the mapper made it."""
    result = steps(join_context(make_bundle, plate_session(touching=set())))
    assert [(s["params"]["operation"], s["params"]["profiles"]) for s in result] == [("join", [0, 1, 2])]


def test_a_profile_that_joins_two_bodies_counts_as_touching(make_bundle):
    session = plate_session(touching={0, 1, 2})
    session.bodies["Lid"] = {"kernel": {"shells": 1}}

    def extrude(fake, params):
        if 0 in params["profiles"]:
            del fake.bodies["Lid"]

    session.effects["solid.extrude"] = extrude
    result = steps(join_context(make_bundle, session))
    assert [s["params"]["operation"] for s in result] == ["join"]
