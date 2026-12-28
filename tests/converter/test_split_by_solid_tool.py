import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.launch import open_session
from scfakes import FakeSession
from scshapes import Box, box_mm, box_topology
from body_ops_support import body_pick, bodymap, context, mapped, split


TARGET = box_mm(Box(0, 0, 0, 20, 10, 10))


def split_session():
    """Body1 is 20 x 10 x 10 mm, Body2 a 4 mm slab through it (x 8..12) that is taller and wider."""
    session = FakeSession({"Body1": TARGET, "Body2": box_mm(Box(8, -5, 0, 12, 15, 30)), "Cyl": box_mm(Box(4, -1, -10, 16, 11, 20))})
    session.topo["Body1"] = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    session.topo["Body2"] = box_topology("Body2", Box(8, -5, 0, 12, 15, 30))
    return session


def test_split_by_a_solid_tool_uses_the_planes_that_cross(make_bundle):
    """The faces at x = 8 and x = 12 cross Body1; the other four faces of the tool do not. Each cut leaves the name on the
    side of the normal, where the next plane is."""
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    steps = mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=split_session()), "SplitBody")
    assert [s["command"] for s in steps] == ["solid.split_body"] * 2
    assert [s["params"]["name"] for s in steps] == ["Split1", "Split1 (2)"]
    assert [s["params"]["body"] for s in steps] == ["Body1", "Body1"]
    planes = [s["params"]["plane"] for s in steps]
    assert [p["origin"] for p in planes] == [[12.0, 0.0, 0.0], [8.0, 0.0, 0.0]]
    assert all(p["normal"] == [-1.0, 0.0, 0.0] for p in planes)
    assert [s["params"]["keep_name_at"][0] for s in steps] == [0.0, 0.0]


def test_split_by_a_solid_tool_with_one_plane_that_crosses(make_bundle):
    session = split_session()
    session.bodies["Body1"] = box_mm(Box(0, 0, 0, 10, 10, 10))
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    steps = mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=session), "SplitBody")
    assert len(steps) == 1 and steps[0]["params"]["plane"]["origin"] == [8.0, 0.0, 0.0]
    assert "keep_name_at" not in steps[0]["params"]


def test_split_by_a_solid_tool_that_misses_does_not_map(make_bundle):
    session = split_session()
    session.bodies["Body1"] = box_mm(Box(100, 0, 0, 120, 10, 10))
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=session), "SplitBody")
    assert "crosses" in err.value.reason


def test_split_by_a_solid_tool_with_crossing_faces_that_are_not_parallel_does_not_map(make_bundle):
    session = split_session()
    session.bodies["Body1"] = box_mm(Box(0, 0, 0, 20, 10, 40))
    session.bodies["Body2"] = box_mm(Box(8, -5, 5, 12, 15, 30))
    session.topo["Body2"] = box_topology("Body2", Box(8, -5, 5, 12, 15, 30))
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=session), "SplitBody")
    assert "parallel" in err.value.reason


def test_split_by_a_solid_tool_with_a_curved_face_does_not_map(make_bundle):
    session = split_session()
    topo = box_topology("Body2", Box(8, -5, 0, 12, 15, 30))
    topo["faces"][0]["surface_type"] = "cylinder"
    session.topo["Body2"] = topo
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=session), "SplitBody")
    assert "not a plane" in err.value.reason


def test_split_of_two_bodies_splits_each(make_bundle):
    session = split_session()
    session.bodies["Body3"] = box_mm(Box(0, 20, 0, 20, 30, 10))
    session.topo["Body3"] = box_topology("Body3", Box(0, 20, 0, 20, 30, 10))
    session.topo["Body2"] = box_topology("Body2", Box(8, -5, 0, 12, 35, 30))
    bodies = bodymap("t1", "t2", "t3")
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t3", "Body3", "bodies"),
                     body_pick("t2", "Body2", "tool")])
    steps = mapped(context(make_bundle, feature, bodies=bodies, session=session), "SplitBody")
    assert [s["params"]["body"] for s in steps] == ["Body1", "Body1", "Body3", "Body3"]
    assert len({s["params"]["name"] for s in steps}) == 4


@pytest.mark.solidcraft
@pytest.mark.parametrize("near, far", [(4, 8), (12, 16)])
def test_live_solid_tool_near_one_end_cuts_with_both_planes(solidcraft_cli, tmp_path, make_bundle, near, far):
    """The larger piece of the first cut is not always the one that the second plane crosses."""
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        for size, corner in (((20, 10, 10), [0, 0, 0]), ((far - near, 20, 30), [near, -5, 0])):
            box = dict(zip(("length", "width", "height"), size), corner=corner)
            session.batch([{"command": "solid.box", "params": box}])
        feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
        session.batch(mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=session), "SplitBody"))
        pieces = [b["bbox"] for b in session.measure([n for n in session.body_names() if n != "Body2"])["bodies"]]
    finally:
        session.close()
    assert sorted((round(b["min"][0], 6), round(b["max"][0], 6)) for b in pieces) == [(0, near), (near, far), (far, 20)]
