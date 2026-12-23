"""The options of Combine, Split Body and Move: a new component, tools that are not extended, and faces."""

import math

import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.picks import Unresolved
from body_ops_support import body_pick, bodymap, combine, context, mapped, move, one_step, split
from scfakes import FakeSession
from test_split_by_sketch_tool import curve_tool, line_sketch

SKETCH_REFS = {0: (7, {"c0": "f_c0", "c1": "f_c1"})}


def result_of(*components):
    return [{"token": f"r{i}", "name": "Body1", "component": c, "faces": 6, "edges": 12, "volume_cm3": 1.0,
             "area_cm2": 6.0, "bbox_cm": [0, 0, 0, 1, 1, 1]} for i, c in enumerate(components)]


def plane_face(name, point, normal):
    return {"index": 0, "name": name, "surface_type": "plane", "area": 100.0, "point": point, "centroid": point,
            "plane_normal": normal}


def face_session(*faces):
    session = FakeSession()
    session.topo["Body1"] = {"body": "Body1", "faces": list(faces), "edges": []}
    return session


def face_pick(point_cm, area_cm2=1.0, token="t1"):
    return {"kind": "face", "role": "inputs", "body_token": token, "point_cm": point_cm, "surface": "Plane",
            "area_cm2": area_cm2}


def translation(x, y, z):
    return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1]


# Combine into a new component

def test_combine_into_a_new_component_keeps_the_target(make_bundle):
    """Fusion leaves the target body as it is, and the result body is in the new component."""
    ctx = context(make_bundle, combine(new_component=True), result=result_of("Body", "Component2"),
                  bodies=bodymap("t1", "t2"))
    copy, join = [(s["command"], s["params"]) for s in mapped(ctx, "Combine")]
    assert copy == ("solid.move", {"name": "Combine1 (copy)", "bodies": ["Body1"], "copy": True,
                                   "body_names": ["Body1 (2)"]})
    assert join[0] == "solid.combine" and join[1]["target"] == "Body1 (2)" and join[1]["tools"] == ["Body2"]
    assert join[1]["new_component"] is True and join[1]["component_name"] == "Component2"


@pytest.mark.parametrize("result, reason", [
    (None, "component"),
    (result_of("Body"), "component"),
    (result_of("A", "B"), "component"),
])
def test_a_new_component_needs_one_name_from_the_result(make_bundle, result, reason):
    ctx = context(make_bundle, combine(new_component=True), result=result, bodies=bodymap("t1", "t2"))
    with pytest.raises(NotMapped, match=reason):
        mapped(ctx, "Combine")


def test_a_component_that_solidcraft_has_takes_the_result(make_bundle):
    """The Occurrence item of the new component is before the combine, so the component is usually there already."""
    session = FakeSession()
    session.components = ["Component2"]
    ctx = context(make_bundle, combine(new_component=True), result=result_of("Body", "Component2"),
                  bodies=bodymap("t1", "t2"), session=session)
    _, join, move_in = [(s["command"], s["params"]) for s in mapped(ctx, "Combine")]
    assert "new_component" not in join[1] and "component_name" not in join[1]
    assert move_in == ("component.move_bodies", {"bodies": ["Body1 (2)"], "component": "Component2"})


def test_several_result_bodies_cannot_move_into_a_component(make_bundle):
    """component.move_bodies takes names, and SolidCraft names the other pieces only when the combine runs."""
    session = FakeSession()
    session.components = ["Component2"]
    ctx = context(make_bundle, combine("Cut", new_component=True), bodies=bodymap("t1", "t2"), session=session,
                  result=result_of("Body", "Component2", "Component2"))
    with pytest.raises(NotMapped, match="2 bodies"):
        mapped(ctx, "Combine")


# Split Body with a tool that is not extended

@pytest.mark.parametrize("cid, sc_curve", [("c0", "f_c0"), ("c1", "f_c1")])
def test_a_curve_that_is_not_extended_cuts_as_drawn(make_bundle, cid, sc_curve):
    feature = split([body_pick("t1", "Body1", "bodies"), curve_tool(cid)], extended=False)
    ctx = context(make_bundle, feature, bodies=bodymap("t1"), sketch=line_sketch(), sketch_refs=SKETCH_REFS)
    p = one_step(ctx, "SplitBody", "solid.split_body")
    assert p == {"name": "Split1", "body": "Body1", "sketch": 7, "line": sc_curve, "extend": False}


def test_a_curve_that_is_not_extended_needs_its_sketch(make_bundle):
    feature = split([body_pick("t1", "Body1", "bodies"), curve_tool("c0")], extended=False)
    with pytest.raises(NotMapped, match="did not build"):
        mapped(context(make_bundle, feature, bodies=bodymap("t1"), sketch=line_sketch()), "SplitBody")


def tool_session(volume, names=("Body1", "Body2")):
    bodies = {n: {"volume_mm3": 1000.0} for n in names}
    bodies["Body2"] = {"volume_mm3": volume}
    session = FakeSession(bodies)
    session.topo["Body2"] = {"body": "Body2", "faces": [plane_face("F", [1.0, 2.0, 3.0], [1, 0, 0])], "edges": []}
    return session


def body_tool_split(token="t2", targets=("t1",)):
    picks = [body_pick(t, "Body" + t[1:], "bodies") for t in targets]
    return split(picks + [body_pick(token, "Body" + token[1:], "tool")], extended=False)


def test_a_surface_body_that_is_not_extended_cuts_as_a_whole_sheet(make_bundle):
    ctx = context(make_bundle, body_tool_split(), bodies=bodymap("t1", "t2"), session=tool_session(None))
    p = one_step(ctx, "SplitBody", "solid.split_body")
    assert p == {"name": "Split1", "body": "Body1", "tool": {"body": "Body2", "point": [1.0, 2.0, 3.0]},
                 "tool_sheet": "body"}


def test_a_solid_that_is_not_extended_cuts_the_inside_from_the_outside(make_bundle):
    ctx = context(make_bundle, body_tool_split(), bodies=bodymap("t1", "t2"), session=tool_session(500.0))
    steps = mapped(ctx, "SplitBody")
    assert [s["command"] for s in steps] == ["solid.move", "solid.combine", "solid.combine"]
    copy, outside, inside = [s["params"] for s in steps]
    assert copy == {"name": "Split1", "bodies": ["Body1"], "copy": True, "body_names": ["Body1 (1)"]}
    assert outside == {"name": "Split1 (2)", "target": "Body1", "tools": ["Body2"], "operation": "cut",
                       "keep_tools": True}
    assert inside == {"name": "Split1 (3)", "target": "Body1 (1)", "tools": ["Body2"], "operation": "intersect",
                      "keep_tools": True}


def test_each_copy_gets_a_free_name(make_bundle):
    bodies = bodymap("t1", "t2", "t3")
    session = tool_session(500.0, names=("Body1", "Body2", "Body3", "Body1 (1)"))
    ctx = context(make_bundle, body_tool_split(targets=("t1", "t3")), bodies=bodies, session=session)
    copies = [s["params"]["body_names"] for s in mapped(ctx, "SplitBody") if s["command"] == "solid.move"]
    assert copies == [["Body1 (2)"], ["Body3 (1)"]]


# Move of faces

def test_move_of_faces_moves_the_leading_face_first(make_bundle):
    session = face_session(plane_face("-x", [0, 5, 5], [-1, 0, 0]), plane_face("+x", [10, 5, 5], [1, 0, 0]))
    feature = move(translation(0.2, 0, 0), [face_pick([0, 0.5, 0.5]), face_pick([1.0, 0.5, 0.5])])
    ctx = context(make_bundle, feature, bodies=bodymap("t1"), session=session)
    steps = mapped(ctx, "Move")
    assert [s["command"] for s in steps] == ["solid.transform_face"] * 2
    assert steps[0]["params"] == {"name": "Move1", "body": "Body1", "face": [10.0, 5.0, 5.0],
                                  "translate": [2.0, 0.0, 0.0]}
    assert steps[1]["params"]["face"] == [0.0, 5.0, 5.0] and steps[1]["params"]["name"] == "Move1 (2)"


def test_move_of_a_face_with_a_turn(make_bundle):
    """A quarter turn about Z through the world origin, then 1 cm along X."""
    session = face_session(plane_face("+x", [10, 5, 5], [1, 0, 0]))
    m = [0, -1, 0, 1.0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    ctx = context(make_bundle, move(m, [face_pick([1.0, 0.5, 0.5])]), bodies=bodymap("t1"), session=session)
    p = one_step(ctx, "Move", "solid.transform_face")
    assert p["axis"] == [0.0, 0.0, 1.0] and p["origin"] == [0, 0, 0] and p["translate"] == [10.0, 0.0, 0.0]
    assert p["angle"] == "90 deg"


@pytest.mark.parametrize("axis, angle", [([1, 0, 0], math.pi), ([0, 1, 0], math.pi), ([1, 1, 0], math.pi),
                                         ([0, 0, -1], 0.01)])
def test_the_turn_of_a_face_move(make_bundle, axis, angle):
    """A half turn has no direction, so either sense of the axis is the same turn."""
    length = math.sqrt(sum(a * a for a in axis))
    x, y, z = [a / length for a in axis]
    c, s, k = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    m = [c + x * x * k, x * y * k - z * s, x * z * k + y * s, 0,
         y * x * k + z * s, c + y * y * k, y * z * k - x * s, 0,
         z * x * k - y * s, z * y * k + x * s, c + z * z * k, 0, 0, 0, 0, 1]
    session = face_session(plane_face("+x", [10, 5, 5], [1, 0, 0]))
    ctx = context(make_bundle, move(m, [face_pick([1.0, 0.5, 0.5])]), bodies=bodymap("t1"), session=session)
    p = one_step(ctx, "Move", "solid.transform_face")
    turn = float(p["angle"].split()[0])
    assert turn == pytest.approx(math.degrees(angle), abs=1e-6)
    sign = 1 if sum(a * b for a, b in zip(p["axis"], (x, y, z))) > 0 else -1
    assert sign == 1 or angle == math.pi
    assert p["axis"] == pytest.approx([sign * x, sign * y, sign * z], abs=1e-6)


def test_a_face_of_a_body_that_is_not_in_solidcraft_is_unresolved(make_bundle):
    feature = move(translation(1, 0, 0), [face_pick([1.0, 0.5, 0.5], token="t9")])
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, feature, bodies=bodymap("t1")), "Move")


def test_move_of_faces_and_bodies_together_does_not_map(make_bundle):
    feature = move(translation(1, 0, 0), [face_pick([1.0, 0.5, 0.5]), body_pick("t1", "Body1", "inputs")])
    with pytest.raises(NotMapped, match="bodies or faces"):
        mapped(context(make_bundle, feature, bodies=bodymap("t1")), "Move")
