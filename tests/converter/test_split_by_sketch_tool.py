import pytest

from sketch_records import curve
from fusion2solidcraft.context import NotMapped
from scbundles import rect_sketch
from body_ops_support import body_pick, bodymap, context, mapped, one_step, split
from test_split_by_face_tool import face_tool
from test_split_by_solid_tool import split_session


def test_split_by_curved_face(make_bundle):
    """The tool is the side face of a cylinder (radius 6 mm, 30 mm high). SolidCraft extends the face's surface."""
    session = split_session()
    side = {"index": 0, "name": "F2:side", "surface_type": "cylinder", "area": 1130.9733552923256,
            "point": [4.188441652443901, 6.491908030996224, 7.973582636323602], "centroid": [10, 5, 5],
            "cylinder": {"origin": [10, 5, -10], "axis": [0, 0, 1], "radius": 6.0}}
    session.topo["Cyl"] = {"body": "Cyl", "faces": [side], "edges": []}
    bodies = bodymap("t1", "t2")
    bodies.bind("t3", "Cyl")
    pick = face_tool("CylinderSurface", [0.4188441652443901, 0.6491908030996224, 0.7973582636323602], 11.309733552923256,
                     token="t3")
    steps = mapped(context(make_bundle, split([body_pick("t1", "Body1", "bodies"), pick]), bodies=bodies,
                           session=session), "SplitBody")
    assert [s["command"] for s in steps] == ["solid.split_body"]
    p = steps[0]["params"]
    assert p["body"] == "Body1" and p["tool"] == {"body": "Cyl", "point": [4.188441652, 6.491908031, 7.973582636]}
    assert "tool_sheet" not in p and p["name"] == "Split1"


def line_sketch(transform=None):
    sketch = rect_sketch(0)
    sketch["curves"] = [
        curve("c0", "SketchLine", {"start": [0.5, -0.5, 0.0], "end": [0.5, 1.5, 0.0]}),
        curve("c1", "SketchArc", {"center": [0, 0, 0], "normal": [0, 0, 1], "reference_vector": [1, 0, 0], "radius": 1.0,
                                  "start_angle": 0.0, "end_angle": 1.0, "start": [1, 0, 0], "end": [0.5, 0.8, 0]}),
    ]
    if transform:
        sketch["transform"] = transform
    return sketch


def curve_tool(cid="c0", point=(0.5, 0.5, 0.0)):
    return {"kind": "sketch_curve", "role": "tool", "sketch_index": 0, "curve_id": cid, "point": list(point)}


def test_split_by_a_sketch_line_uses_its_plane(make_bundle):
    """A line along sketch y at x = 5 mm on the XY plane: the plane x = 5 mm, its normal along the line times the
    sketch normal (+y times +z = +x)."""
    session = split_session()
    ctx = context(make_bundle, split([body_pick("t1", "Body1", "bodies"), curve_tool()]), bodies=bodymap("t1"),
                  session=session, sketch=line_sketch())
    p = one_step(ctx, "SplitBody", "solid.split_body")
    assert p["body"] == "Body1" and p["plane"] == {"origin": [5.0, 5.0, 0.0], "normal": [1.0, 0.0, 0.0]}


def test_split_by_a_sketch_line_on_a_moved_sketch(make_bundle):
    """The sketch x is world +X, its y is world +Z and its normal is world -Y. The line goes along sketch y, so along
    world +Z; times the normal -Y it gives world +X."""
    transform = [1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1]
    ctx = context(make_bundle, split([body_pick("t1", "Body1", "bodies"), curve_tool(point=(0.5, 0.0, 0.5))]),
                  bodies=bodymap("t1"), session=split_session(), sketch=line_sketch(transform))
    p = one_step(ctx, "SplitBody", "solid.split_body")
    assert p["plane"]["normal"] == [1.0, 0.0, 0.0]
    assert p["plane"]["origin"] == [5.0, 0.0, 5.0]


def test_split_by_arc_uses_sketch_feature_id(make_bundle):
    """The step holds the integer feature id that sketch.create returned in `sketch`, not the sketch name, and the SolidCraft curve id."""
    ctx = context(make_bundle, split([body_pick("t1", "Body1", "bodies"), curve_tool("c1")]), bodies=bodymap("t1"),
                  session=split_session(), sketch=line_sketch(), sketch_refs={0: (7, {"c0": "f_c0", "c1": "f_c1"})})
    p = one_step(ctx, "SplitBody", "solid.split_body")
    assert p["body"] == "Body1" and p["sketch"] == 7 and p["line"] == "f_c1" and "plane" not in p
    assert type(p["sketch"]) is int


def test_split_by_curve_of_unbuilt_sketch_not_mapped(make_bundle):
    ctx = context(make_bundle, split([body_pick("t1", "Body1", "bodies"), curve_tool("c1")]), bodies=bodymap("t1"),
                  session=split_session(), sketch=line_sketch())
    with pytest.raises(NotMapped) as err:
        mapped(ctx, "SplitBody")
    assert "did not build" in err.value.reason


def test_split_by_curve_without_a_solidcraft_id_not_mapped(make_bundle):
    ctx = context(make_bundle, split([body_pick("t1", "Body1", "bodies"), curve_tool("c1")]), bodies=bodymap("t1"),
                  session=split_session(), sketch=line_sketch(), sketch_refs={0: (7, {"c0": "f_c0"})})
    with pytest.raises(NotMapped):
        mapped(ctx, "SplitBody")


def test_split_of_two_bodies_by_an_arc_makes_one_step_each(make_bundle):
    picks = [body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "bodies"), curve_tool("c1")]
    ctx = context(make_bundle, split(picks), bodies=bodymap("t1", "t2"), session=split_session(), sketch=line_sketch(),
                  sketch_refs={0: (7, {"c1": "f_c1"})})
    steps = mapped(ctx, "SplitBody")
    assert [(s["params"]["body"], s["params"]["name"]) for s in steps] == [("Body1", "Split1"), ("Body2", "Split1 (2)")]


def test_split_by_a_sketch_line_that_is_not_extended_does_not_map(make_bundle):
    ctx = context(make_bundle, split([body_pick("t1", "Body1", "bodies"), curve_tool()], extended=False),
                  bodies=bodymap("t1"), session=split_session(), sketch=line_sketch())
    with pytest.raises(NotMapped):
        mapped(ctx, "SplitBody")


def test_split_by_a_construction_plane_is_an_add_in_gap(make_bundle):
    """The add-in lists a construction plane as the tool in unreadable_picks and writes no tool pick."""
    feature = split([body_pick("t1", "Body1", "bodies")], unreadable_picks=["ConstructionPlane"])
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1"), session=split_session()), "SplitBody")
    assert "ConstructionPlane" in err.value.reason


@pytest.mark.parametrize("feature, bodies", [
    (split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")], extended=None), ("t1", "t2")),
    (split([body_pick("t2", "Body2", "tool")]), ("t2",)),
    (split([body_pick("t1", "Body1", "bodies")]), ("t1",)),
])
def test_split_without_what_it_needs_does_not_map(make_bundle, feature, bodies):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, bodies=bodymap(*bodies), session=split_session()), "SplitBody")
