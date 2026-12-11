from pathlib import Path

import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.picks import Unresolved
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm, box_topology
from scbundles import rect_sketch, timeline_item

BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"
DEFINITIONS = {"Remove": "remove_properties", "SplitBody": "split_body_properties", "Combine": "combine_properties",
               "Move": "move_properties", "CopyPasteBody": "copy_paste_body_properties"}
TYPES = tuple(DEFINITIONS)


def check_properties(rec):
    """Errors of the record's properties against the definition of its type. The catch-all branch of the schema's
    anyOf accepts every type but Extrude, so the definition is used directly."""
    schema = _load_schema("feature")
    return validate(rec["properties"], {"$ref": "#/definitions/" + DEFINITIONS[rec["type"]],
                                        "definitions": schema["definitions"]})


def body_pick(token, name, role):
    return {"kind": "body", "token": token, "name": name, "component": "Body", "role": role}


def record(kind, picks, props=None, name=None, index=1):
    return {"index": index, "name": name or kind + "1", "type": kind, "properties": props or {}, "picks": picks}


def combine(operation="Join", keep=False, new_component=False, tools=("t2",), target="t1"):
    props = {"operation": operation, "is_keep_tool_bodies": keep, "is_new_component": new_component}
    picks = [body_pick(target, "Body" + target[1:], "target")] + [body_pick(t, "Body" + t[1:], "tools") for t in tools]
    return record("Combine", picks, props, "Combine1")


def split(picks, extended=True, **props):
    return record("SplitBody", picks, dict({"is_splitting_tool_extended": extended}, **props), "Split1")


def move(transform, picks=None):
    return record("Move", picks if picks is not None else [body_pick("t1", "Body1", "inputs")],
                  {"transform": transform}, "Move1")


def translation(x, y, z):
    return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1]


def bodymap(*tokens):
    bodies = BodyMap()
    for t in tokens:
        bodies.bind(t, "Body" + t[1:])
    return bodies


def context(make_bundle, feature, result=None, bodies=None, session=None, sketch=None, params=(), sketch_refs=None):
    kind = feature["type"]
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, feature["name"], kind)],
                       features={1: feature}, sketches={0: sketch or rect_sketch(0)},
                       results={1: result} if result is not None else None)
    bundle = load_bundle(path)
    return FeatureContext(bundle=bundle, index=1, feature=bundle.feature(1), bodies=bodies or BodyMap(),
                          params=ParamMap(list(params)), session=session or FakeSession(), sketches={0: "Sketch1"},
                          sketch_refs=sketch_refs if sketch_refs is not None else {})


def mapped(ctx, kind):
    return MAPPERS[kind](ctx)


def one_step(ctx, kind, command):
    steps = mapped(ctx, kind)
    assert [s["command"] for s in steps] == [command]
    return steps[0]["params"]


# --- the schema ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["remove", "split_body", "combine", "move", "copy_paste_body"])
def test_fixture_records_match_the_schema(name):
    """Every record of the five types in the fixture bundles validates against the definition of its type."""
    bundle = load_bundle(str(BUNDLES / (name + ".fusion-bundle")))
    found = 0
    for item in bundle.timeline:
        try:
            rec = bundle.feature(item.index)
        except KeyError:
            continue
        if rec["type"] in TYPES:
            found += 1
            assert check_properties(rec) == [], rec["name"]
    assert found


@pytest.mark.parametrize("kind, bad", [
    ("SplitBody", {}),
    ("SplitBody", {"is_splitting_tool_extended": "yes"}),
    ("Combine", {"operation": "Join", "is_keep_tool_bodies": False}),
    ("Combine", {"operation": "Glue", "is_keep_tool_bodies": False, "is_new_component": False}),
    ("Move", {}),
    ("Move", {"transform": [1, 0, 0]}),
    ("Remove", {"read_errors": "x"}),
    ("CopyPasteBody", {"unreadable_picks": [1]}),
])
def test_records_that_the_add_in_does_not_write_are_refused(kind, bad):
    assert check_properties(record(kind, [], bad)) != []


def test_records_with_null_for_a_failed_read_match_the_schema():
    assert check_properties(split([], None)) == []
    assert check_properties(record("Combine", [], {"operation": None, "is_keep_tool_bodies": None,
                                                   "is_new_component": None})) == []
    assert check_properties(move(None)) == []


# --- Remove ----------------------------------------------------------------------------------------------------------

def test_remove_maps_to_solid_remove_and_forgets_the_body(make_bundle):
    bodies = bodymap("t1", "t2")
    ctx = context(make_bundle, record("Remove", [body_pick("t2", "Body2", "item")], name="RemoveBody-Body2"),
                  bodies=bodies)
    assert one_step(ctx, "Remove", "solid.remove") == {"name": "RemoveBody-Body2", "bodies": ["Body2"]}
    assert not bodies.has("t2") and bodies.has("t1")


def test_remove_of_a_body_that_is_not_in_solidcraft_is_unresolved(make_bundle):
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, record("Remove", [body_pick("gone", "Ghost", "item")]), bodies=bodymap("t1")),
               "Remove")


@pytest.mark.parametrize("props", [{"unreadable_picks": ["ConstructionPlane"]}, {"read_errors": ["picks item: X"]}])
def test_remove_with_an_incomplete_record_does_not_map(make_bundle, props):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, record("Remove", [body_pick("t1", "Body1", "item")], props), bodies=bodymap("t1")),
               "Remove")


def test_remove_without_a_body_does_not_map(make_bundle):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, record("Remove", [])), "Remove")


# --- Combine ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("operation, op", [("Join", "join"), ("Cut", "cut"), ("Intersect", "intersect")])
def test_combine_operations(make_bundle, operation, op):
    ctx = context(make_bundle, combine(operation), bodies=bodymap("t1", "t2"))
    assert one_step(ctx, "Combine", "solid.combine") == {"name": "Combine1", "target": "Body1", "tools": ["Body2"],
                                                           "operation": op}


def test_combine_keep_tools(make_bundle):
    ctx = context(make_bundle, combine("Cut", keep=True, tools=("t2", "t3")), bodies=bodymap("t1", "t2", "t3"))
    p = one_step(ctx, "Combine", "solid.combine")
    assert p["keep_tools"] is True and p["tools"] == ["Body2", "Body3"] and p["operation"] == "cut"


def test_combine_without_keep_leaves_the_default(make_bundle):
    p = one_step(context(make_bundle, combine(), bodies=bodymap("t1", "t2")), "Combine", "solid.combine")
    assert "keep_tools" not in p


@pytest.mark.parametrize("change, reason", [
    ({"operation": "NewBody"}, "operation"),
    ({"operation": None}, "operation"),
    ({"is_keep_tool_bodies": None}, "keep"),
    ({"is_new_component": True}, "new component"),
    ({"is_new_component": None}, "new component"),
    ({"read_errors": ["operation: X"]}, "read"),
    ({"unreadable_picks": ["BRepFace"]}, "record"),
])
def test_combine_options_that_do_not_map(make_bundle, change, reason):
    feature = combine()
    feature["properties"].update(change)
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2")), "Combine")
    assert reason in err.value.reason and err.value.suggestion


def test_combine_needs_one_target_and_a_tool(make_bundle):
    feature = combine()
    feature["picks"] = feature["picks"][:1]
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2")), "Combine")


def test_combine_tool_that_is_not_in_solidcraft_is_unresolved(make_bundle):
    with pytest.raises(Unresolved):
        mapped(context(make_bundle, combine(), bodies=bodymap("t1")), "Combine")


# --- Move ------------------------------------------------------------------------------------------------------------

def test_move_translation_is_in_mm(make_bundle):
    p = one_step(context(make_bundle, move(translation(3.0, -0.5, 0.25)), bodies=bodymap("t1")), "Move", "solid.move")
    assert p == {"name": "Move1", "bodies": ["Body1"], "translate": [30.0, -5.0, 2.5]}


def test_move_with_a_rotation_gives_the_matrix(make_bundle):
    """A quarter turn about Z with the translation (0.5, 0, 0) cm."""
    m = [0, -1, 0, 0.5, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    p = one_step(context(make_bundle, move(m), bodies=bodymap("t1")), "Move", "solid.move")
    assert p["matrix"] == [0, -1, 0, 5.0, 1, 0, 0, 0.0, 0, 0, 1, 0.0, 0, 0, 0, 1] and "translate" not in p


def test_move_of_several_bodies(make_bundle):
    picks = [body_pick("t2", "Body2", "inputs"), body_pick("t1", "Body1", "inputs")]
    p = one_step(context(make_bundle, move(translation(1, 0, 0), picks), bodies=bodymap("t1", "t2")), "Move",
                 "solid.move")
    assert p["bodies"] == ["Body2", "Body1"]


@pytest.mark.parametrize("feature, reason", [
    (move(None), "transform"),
    (move(translation(1, 0, 0), [{"kind": "face", "role": "inputs", "body_token": "t1", "point_cm": [0, 0, 0]}]),
     "bodies"),
    (move(translation(1, 0, 0), []), "bodies"),
])
def test_move_that_does_not_map(make_bundle, feature, reason):
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, bodies=bodymap("t1")), "Move")
    assert reason in err.value.reason


def test_move_with_unreadable_inputs_does_not_map(make_bundle):
    feature = move(translation(1, 0, 0))
    feature["properties"]["unreadable_picks"] = ["Component"]
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, bodies=bodymap("t1")), "Move")


# --- Copy/Paste Body -------------------------------------------------------------------------------------------------

def test_copy_paste_body_makes_a_copy_named_as_in_fusion(make_bundle):
    bodies = bodymap("t1")
    feature = record("CopyPasteBody", [body_pick("t1", "Body1", "source")], name="CopyPasteBodies1")
    ctx = context(make_bundle, feature, [box_cm("t2", "Body2", Box(0, 0, 0, 20, 10, 10))], bodies)
    assert one_step(ctx, "CopyPasteBody", "solid.move") == {
        "name": "CopyPasteBodies1", "bodies": ["Body1"], "copy": True, "body_names": ["Body2"]}
    assert bodies.sc_name("t2") == "Body2"


def test_copy_paste_body_name_taken_gets_a_suffix(make_bundle):
    bodies = bodymap("t1")
    bodies.bind("t9", "Body2", "Other")
    feature = record("CopyPasteBody", [body_pick("t1", "Body1", "source")])
    ctx = context(make_bundle, feature, [box_cm("t2", "Body2", Box(0, 0, 0, 1, 1, 1))], bodies)
    assert one_step(ctx, "CopyPasteBody", "solid.move")["body_names"] == ["Body2 (2)"]


def test_copy_paste_body_result_count_must_match(make_bundle):
    feature = record("CopyPasteBody", [body_pick("t1", "Body1", "source")])
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, [], bodymap("t1")), "CopyPasteBody")


def test_copy_paste_body_without_source_does_not_map(make_bundle):
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, record("CopyPasteBody", []), []), "CopyPasteBody")


# --- Split Body ------------------------------------------------------------------------------------------------------

TARGET = box_mm(Box(0, 0, 0, 20, 10, 10))


def split_session():
    """Body1 is 20 x 10 x 10 mm, Body2 a 4 mm slab through it (x 8..12) that is taller and wider."""
    session = FakeSession({"Body1": TARGET, "Body2": box_mm(Box(8, -5, 0, 12, 15, 30)), "Cyl": box_mm(Box(4, -1, -10, 16, 11, 20))})
    session.topo["Body2"] = box_topology("Body2", Box(8, -5, 0, 12, 15, 30))
    return session


def test_split_by_a_solid_tool_uses_the_planes_that_cross(make_bundle):
    """The faces at x = 8 and x = 12 cross Body1; the other four faces of the tool do not. SolidCraft keeps the
    original on the side of the normal, so the far plane goes first."""
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    steps = mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=split_session()), "SplitBody")
    assert [s["command"] for s in steps] == ["solid.split_body"] * 2
    assert [s["params"]["name"] for s in steps] == ["Split1", "Split1 (2)"]
    assert [s["params"]["body"] for s in steps] == ["Body1", "Body1"]
    planes = [s["params"]["plane"] for s in steps]
    assert [p["origin"] for p in planes] == [[12.0, 0.0, 0.0], [8.0, 0.0, 0.0]]
    assert all(p["normal"] == [-1.0, 0.0, 0.0] for p in planes)


def test_split_by_a_solid_tool_with_one_plane_that_crosses(make_bundle):
    session = split_session()
    session.bodies["Body1"] = box_mm(Box(0, 0, 0, 10, 10, 10))
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")])
    steps = mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=session), "SplitBody")
    assert len(steps) == 1 and steps[0]["params"]["plane"]["origin"] == [8.0, 0.0, 0.0]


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


def test_split_by_a_solid_tool_that_is_not_extended_does_not_map(make_bundle):
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t2", "Body2", "tool")], extended=False)
    with pytest.raises(NotMapped):
        mapped(context(make_bundle, feature, bodies=bodymap("t1", "t2"), session=split_session()), "SplitBody")


def face_tool(surface, point_cm, area_cm2, token="t2"):
    return {"kind": "face", "role": "tool", "token": "f", "body_token": token, "point_cm": point_cm,
            "surface": surface, "area_cm2": area_cm2}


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


def line_sketch(transform=None):
    sketch = rect_sketch(0)
    sketch["curves"] = [{"id": "c0", "type": "SketchLine", "construction": False, "reference": False,
                         "geometry": {"start": [0.5, -0.5, 0.0], "end": [0.5, 1.5, 0.0]}, "projected_from": None},
                        {"id": "c1", "type": "SketchArc", "construction": False, "reference": False,
                         "geometry": {"center": [0, 0, 0], "normal": [0, 0, 1], "reference_vector": [1, 0, 0], "radius": 1.0, "start_angle": 0.0, "end_angle": 1.0,
                                      "start": [1, 0, 0], "end": [0.5, 0.8, 0]}, "projected_from": None}]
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


def test_split_of_two_bodies_splits_each(make_bundle):
    session = split_session()
    session.bodies["Body3"] = box_mm(Box(0, 20, 0, 20, 30, 10))
    session.topo["Body2"] = box_topology("Body2", Box(8, -5, 0, 12, 35, 30))
    bodies = bodymap("t1", "t2", "t3")
    feature = split([body_pick("t1", "Body1", "bodies"), body_pick("t3", "Body3", "bodies"),
                     body_pick("t2", "Body2", "tool")])
    steps = mapped(context(make_bundle, feature, bodies=bodies, session=session), "SplitBody")
    assert [s["params"]["body"] for s in steps] == ["Body1", "Body1", "Body3", "Body3"]
    assert len({s["params"]["name"] for s in steps}) == 4


# --- the pieces that fall back ---------------------------------------------------------------------------------------

def test_used_up_roles_follow_the_pick_fields():
    """Remove uses up its item and Combine its tools. The other three types change bodies that their result lists."""
    from fusion2solidcraft.fallback import USED_UP_ROLES
    from fusion_bundle_export.export_features import PICK_FIELDS

    assert USED_UP_ROLES["Remove"] == "item" and USED_UP_ROLES["Combine"] == "tools"
    for kind in ("Remove", "Combine"):
        assert USED_UP_ROLES[kind] in [role for _, role in PICK_FIELDS[kind]]
    assert not {"SplitBody", "Move", "CopyPasteBody"} & set(USED_UP_ROLES)


def test_registered_by_timeline_type():
    from fusion2solidcraft.mappers import mapper_for

    assert mapper_for("RemoveFeature") is MAPPERS["Remove"]
    assert mapper_for("adsk::fusion::SplitBodyFeature") is MAPPERS["SplitBody"]
    assert mapper_for("CombineFeature") is MAPPERS["Combine"]
    assert mapper_for("MoveFeature") is MAPPERS["Move"]
    assert mapper_for("CopyPasteBodyFeature") is MAPPERS["CopyPasteBody"]


# --- live: each fixture bundle through convert() --------------------------------------------------------------------

def run_fixture(name, solidcraft_cli, tmp_path):
    report = Report()
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        convert(load_bundle(str(BUNDLES / (name + ".fusion-bundle"))), session, report, lambda *a: None)
        bodies = {b["name"]: b for b in session.measure()["bodies"]}
    finally:
        session.close()
    return report, bodies


def statuses(report):
    return [(i["name"], i["status"]) for i in report.items]


@pytest.mark.solidcraft
def test_live_remove(solidcraft_cli, tmp_path):
    """Body2 is removed: SolidCraft keeps Body1 only."""
    report, bodies = run_fixture("remove", solidcraft_cli, tmp_path)
    assert statuses(report)[-1] == ("RemoveBody-Body2", "converted"), report.items
    assert not report.items[-1]["losses"] and list(bodies) == ["Body1"]
    assert report.final_check["ok"] is True, report.final_check


@pytest.mark.solidcraft
def test_live_split_body(solidcraft_cli, tmp_path):
    """Split1 cuts Body1 with the faces of Body2 (three pieces); Split2 cuts Body5 with a sketch line (two pieces)."""
    report, bodies = run_fixture("split_body", solidcraft_cli, tmp_path)
    by_name = dict(statuses(report))
    assert by_name["Split1"] == "converted" and by_name["Split2"] == "converted", report.items
    assert report.final_check["ok"] is True, report.final_check
    assert len(bodies) == 6


def expected_below(kind):
    """Volume in mm3 of the part of the 10 mm cube (1000 mm3) under the curve (sketch y below it), 10 mm deep."""
    if kind == "spline":  # the parabola y = 2 + 12 t - 12 t^2 at x = -5 + 20 t: its area over x in 0..10 is 47.5 mm2
        return 475.0
    cy, r, n = -10.0 / 3, 34.0 / 3, 100000  # the arc through (-5, 2), (5, 8), (15, 2): y over x in 0..10, midpoint rule
    area = sum(min(10.0, max(0.0, cy + (r * r - (5.0 - (i + 0.5) / n * 10.0) ** 2) ** 0.5)) for i in range(n)) * 10.0 / n
    return area * 10.0


@pytest.mark.solidcraft
@pytest.mark.parametrize("kind", ["arc", "spline"])
def test_live_split_by_a_sketch_curve(solidcraft_cli, kind):
    """A box split by an arc or a spline (probe p6): the sketch feature id from the sketch.create reply and the curve id
    from the curve map give two bodies."""
    from fusion2solidcraft.sketches import sketch_build
    from test_sketches import curve, nurbs, sketch as sketch_record, PMAP
    geometry = {"SketchArc": {"center": [0.5, -0.3333333333, 0], "normal": [0, 0, 1], "reference_vector": [1, 0, 0],
                              "radius": 1.1333333333, "start_angle": 0.0, "end_angle": 3.0, "start": [1.5, 0.2, 0],
                              "end": [-0.5, 0.2, 0]},
                "SketchFittedSpline": nurbs([[-0.5, 0.2, 0], [0.5, 0.8, 0], [1.5, 0.2, 0]], 2)}
    ctype = "SketchArc" if kind == "arc" else "SketchFittedSpline"
    record = sketch_record([curve("k", ctype, geometry[ctype])], name="SplitS")
    steps, losses, ids = sketch_build(2, record, PMAP)
    box = {"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "corner": [0, 0, 0],
                                              "operation": "new", "body_name": "A", "name": "A"}}
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch([box] + steps)
        feature = results[1]["sketch"]
        ctx = FeatureContext(bundle=None, index=3, feature={}, bodies=BodyMap(), params=ParamMap([]), session=session,
                             sketch_refs={2: (feature, ids)})
        sketch_id, line = ctx.sketch_ref(2, "k")
        reply = session.batch([{"command": "solid.split_body", "params": {"body": "A", "sketch": sketch_id, "line": line}}])[0]
        measured = session.measure()["bodies"]
        bodies = [b["name"] for b in measured]
    finally:
        session.close()
    assert isinstance(feature, int) and len(bodies) == 2, (reply, bodies)
    volumes = {b["name"]: b["volume_mm3"] for b in measured}
    assert sum(volumes.values()) == pytest.approx(1000.0)
    below = expected_below(kind)
    assert sorted(volumes.values()) == pytest.approx(sorted([below, 1000.0 - below]), rel=1e-3), volumes
    # SolidCraft keeps the name A on the side to the right of the curve's direction: below the spline (drawn left to right),
    # above the arc (drawn right to left).
    assert volumes["A"] == pytest.approx(below if kind == "spline" else 1000.0 - below, rel=1e-3), volumes


@pytest.mark.solidcraft
def test_live_combine(solidcraft_cli, tmp_path):
    """Combine1 joins Body2 to Body1 (2.15 cm3); Combine2 cuts Body3 from it (1.79 cm3)."""
    report, bodies = run_fixture("combine", solidcraft_cli, tmp_path)
    by_name = dict(statuses(report))
    assert by_name["Combine1"] == "converted" and by_name["Combine2"] == "converted", report.items
    assert [b["volume_mm3"] for b in bodies.values()] == [pytest.approx(1790.0)]
    assert report.final_check["ok"] is True, report.final_check


@pytest.mark.solidcraft
def test_live_move(solidcraft_cli, tmp_path):
    """Move1 moves Body1 3 cm along X."""
    report, bodies = run_fixture("move", solidcraft_cli, tmp_path)
    assert dict(statuses(report))["Move1"] == "converted", report.items
    (body,) = bodies.values()
    assert body["bbox"]["min"][0] == pytest.approx(30.0) and body["bbox"]["max"][0] == pytest.approx(50.0)
    assert report.final_check["ok"] is True, report.final_check


@pytest.mark.solidcraft
def test_live_copy_paste_body(solidcraft_cli, tmp_path):
    """CopyPasteBodies1 makes Body2 as a copy of Body1, in the same place."""
    report, bodies = run_fixture("copy_paste_body", solidcraft_cli, tmp_path)
    assert dict(statuses(report))["CopyPasteBodies1"] == "converted", report.items
    assert sorted(bodies) == ["Body1", "Body2"]
    assert report.final_check["ok"] is True, report.final_check


def test_an_integer_combine_operation_matches_the_schema_and_falls_back(make_bundle):
    rec = combine(operation=7)
    assert check_properties(rec) == []
    with pytest.raises(NotMapped, match="unknown operation value 7"):
        mapped(context(make_bundle, rec, bodies=bodymap("t1", "t2")), "Combine")
    assert check_properties(combine(operation=True)) != []
