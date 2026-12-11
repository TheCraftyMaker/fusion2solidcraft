import pytest

from fusion2solidcraft.picks import Unresolved
from scshapes import Box, box_topology
from body_ops_support import body_pick, bodymap, context, mapped, split
from test_split_by_solid_tool import split_session


def face_tool(surface, point_cm, area_cm2, token="t2"):
    return {"kind": "face", "role": "tool", "token": "f", "body_token": token, "point_cm": point_cm,
            "surface": surface, "area_cm2": area_cm2}


def test_split_by_a_face_that_is_not_extended_cuts_with_the_face_only(make_bundle):
    session = split_session()
    pick = face_tool("Plane", [0.8, 0.5, 1.5], 8.0)
    topo = box_topology("Body2", Box(8, -5, 0, 12, 15, 30))
    session.topo["Body2"] = topo
    pick["point_cm"] = [0.8, 0.5, 1.5]
    pick["area_cm2"] = 6.0
    steps = mapped(context(make_bundle, split([body_pick("t1", "Body1", "bodies"), pick], extended=False),
                           bodies=bodymap("t1", "t2"), session=session), "SplitBody")
    p = steps[0]["params"]
    assert p["tool_sheet"] == "faces" and p["tool"]["body"] == "Body2"


def test_split_by_a_face_with_another_area_is_unresolved(make_bundle):
    session = split_session()
    pick = face_tool("Plane", [0.8, 0.5, 1.5], 9.0)
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, split([body_pick("t1", "Body1", "bodies"), pick]), bodies=bodymap("t1", "t2"),
                       session=session), "SplitBody")
