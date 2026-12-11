"""Face operations: Offset Faces (Press Pull), Delete Face, Fillet and Shell."""

from pathlib import Path

import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap, FeatureContext, NotMapped
from fusion2solidcraft.convert import convert
from fusion2solidcraft.mappers import MAPPERS, mapper_for
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.picks import Unresolved
from fusion2solidcraft.report import Report
from fusion2solidcraft.launch import open_session
from scfakes import FakeSession
from scshapes import Box, box_topology
from scbundles import timeline_item

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"
TYPES = ("OffsetFaces", "DeleteFace", "Fillet", "Shell")
BODY_TOKEN = "t1"
INDEX = 2


def expr(text, value):
    return {"expression": text, "value": value}


def face(point_cm, area_cm2, surface="Plane", role="faces"):
    return {"kind": "face", "token": "f", "body_token": BODY_TOKEN, "point_cm": list(point_cm), "surface": surface,
            "area_cm2": area_cm2, "role": role}


def edge(point_cm, length_cm=1.0, role="edges.0", curve="Line3D"):
    return {"kind": "edge", "token": "e", "body_token": BODY_TOKEN, "point_cm": list(point_cm), "curve": curve,
            "length_cm": length_cm, "role": role}


TOP = face([1.0, 0.5, 1.0], 2.0)
# The vertical edges of a 20 x 10 x 10 mm box, as the add-in records them: the middle of the edge, in cm.
CORNERS = [[0.0, 1.0, 0.5], [2.0, 1.0, 0.5], [2.0, 0.0, 0.5], [0.0, 0.0, 0.5]]


def feature(type_, props, picks):
    return {"index": INDEX, "name": type_ + "1", "type": type_, "properties": props, "picks": picks}


def offset_feature(distance=expr("press", 0.3), picks=(TOP,)):
    return feature("OffsetFaces", {"distance": distance}, [dict(p, role="faces") for p in picks])


def fillet_feature(sets=None, picks=None, **props):
    sets = sets if sets is not None else [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("fillet_r", 0.2)}]
    if picks is None:
        picks = [edge(p) for p in CORNERS]
    base = {"fillet_feature_type": "Rule", "is_g2": False, "is_rolling_ball_corner": True, "is_tangent_chain": True,
            "edge_sets": sets}
    base.update(props)
    return feature("Fillet", base, picks)


def shell_feature(inside=expr("wall", 0.2), outside=None, picks=(TOP,), **props):
    base = {"shell_type": "Sharp", "inside_thickness": inside, "outside_thickness": outside, "is_tangent_chain": False}
    base.update(props)
    return feature("Shell", base, [dict(p, role="inputs") for p in picks])


def model_param(role, expression, unit="mm", owner=INDEX):
    return {"name": "d9", "kind": "model", "expression": expression, "value": 0.2, "unit": unit, "owner": owner,
            "role": role}


USER = [{"name": "wall", "kind": "user", "expression": "2 mm", "value": 0.2, "unit": "mm", "owner": None, "role": None}]


def context(make_bundle, record, params=(), topology=None):
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                        timeline_item(INDEX, record["name"], record["type"])], features={INDEX: record})
    bundle = load_bundle(path)
    bodies = BodyMap()
    bodies.bind(BODY_TOKEN, "Body1")
    session = FakeSession()
    session.topo["Body1"] = topology or box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    return FeatureContext(bundle=bundle, index=INDEX, feature=bundle.feature(INDEX), bodies=bodies,
                          params=ParamMap(list(params)), session=session)


def steps_of(ctx, key, commands):
    steps = MAPPERS[key](ctx)
    assert [s["command"] for s in steps] == commands
    return [s["params"] for s in steps]


def test_face_ops_are_registered_by_their_timeline_type():
    for type_ in TYPES:
        assert mapper_for(type_) is MAPPERS[type_]
        assert mapper_for(type_ + "Feature") is MAPPERS[type_]
        assert mapper_for("adsk::fusion::" + type_ + "Feature") is MAPPERS[type_]


# --- schema ------------------------------------------------------------------------------------------------------

DEFINITIONS = {"OffsetFaces": "offset_faces_properties", "DeleteFace": "delete_face_properties",
               "Fillet": "fillet_properties", "Shell": "shell_properties"}


def fixture_records():
    for name in ("offset_faces", "delete_face", "fillet", "shell"):
        bundle = load_bundle(str(FIXTURES / (name + ".fusion-bundle")))
        for item in bundle.timeline:
            try:
                record = bundle.feature(item.index)
            except KeyError:
                continue
            if record["type"] in TYPES:
                yield name, record


def test_fixture_records_match_the_schema():
    """Every record of the four types in the fixture bundles validates, as a whole and against its own properties
    definition (the anyOf of the feature schema lets a type that is not Extrude through its first branch)."""
    schema = _load_schema("feature")
    seen = set()
    for name, record in fixture_records():
        assert validate(record, schema) == [], name
        wrapper = {"$ref": "#/definitions/" + DEFINITIONS[record["type"]], "definitions": schema["definitions"]}
        assert validate(record["properties"], wrapper) == [], name
        seen.add(record["type"])
    assert seen == set(TYPES)


@pytest.mark.parametrize("type_, props, broken", [
    ("Fillet", fillet_feature()["properties"], {"edge_sets": "none"}),
    ("Fillet", fillet_feature()["properties"], {"is_g2": "yes"}),
    ("Shell", shell_feature()["properties"], {"inside_thickness": {"expression": "wall"}}),
    ("OffsetFaces", offset_feature()["properties"], {"distance": 0.3}),
    ("DeleteFace", {}, {"read_errors": "x"}),
])
def test_schema_refuses_a_malformed_property(type_, props, broken):
    schema = _load_schema("feature")
    wrapper = {"$ref": "#/definitions/" + DEFINITIONS[type_], "definitions": schema["definitions"]}
    assert validate(props, wrapper) == []
    assert validate(dict(props, **broken), wrapper) != []


@pytest.mark.parametrize("type_, key", [("Fillet", "edge_sets"), ("Fillet", "is_tangent_chain"),
                                        ("Shell", "outside_thickness"), ("OffsetFaces", "distance")])
def test_schema_requires_the_keys_the_add_in_always_writes(type_, key):
    props = {"Fillet": fillet_feature, "Shell": shell_feature, "OffsetFaces": offset_feature}[type_]()["properties"]
    schema = _load_schema("feature")
    wrapper = {"$ref": "#/definitions/" + DEFINITIONS[type_], "definitions": schema["definitions"]}
    del props[key]
    assert validate(props, wrapper) != []


# --- Offset Faces -------------------------------------------------------------------------------------------------

def test_offset_faces_maps_to_solid_offset_face(make_bundle):
    ctx = context(make_bundle, offset_feature(), [model_param("distance", "press")])
    (p,) = steps_of(ctx, "OffsetFaces", ["solid.offset_face"])
    assert p == {"name": "OffsetFaces1", "body": "Body1", "faces": [[10.0, 5.0, 10.0]], "distance": "press"}


def test_offset_faces_without_a_model_parameter_gives_the_recorded_distance(make_bundle):
    ctx = context(make_bundle, offset_feature(expr("-1.5 mm", -0.15)))
    (p,) = steps_of(ctx, "OffsetFaces", ["solid.offset_face"])
    assert p["distance"] == "-1.5 mm"


def test_offset_faces_without_a_distance_is_not_mapped(make_bundle):
    with pytest.raises(NotMapped, match="distance"):
        MAPPERS["OffsetFaces"](context(make_bundle, offset_feature(None)))


def test_offset_faces_without_faces_is_not_mapped(make_bundle):
    with pytest.raises(NotMapped, match="face"):
        MAPPERS["OffsetFaces"](context(make_bundle, offset_feature(picks=())))


def test_offset_faces_on_two_bodies_is_not_mapped(make_bundle):
    other = dict(TOP, body_token="t2")
    ctx = context(make_bundle, offset_feature(picks=(TOP, other)))
    ctx.bodies.bind("t2", "Body2")
    ctx.session.topo["Body2"] = box_topology("Body2", Box(0, 0, 0, 20, 10, 10))
    with pytest.raises(NotMapped, match="more than one body"):
        MAPPERS["OffsetFaces"](ctx)


# --- Delete Face --------------------------------------------------------------------------------------------------

def hole_topology():
    """A 20 x 10 x 10 mm box with a through hole of diameter 6 mm at (10, 5), whose wall is one cylinder face."""
    topo = box_topology("Body1", Box(0, 0, 0, 20, 10, 10))
    topo["faces"].append({"index": 6, "name": "F6", "area": 188.4955592153876, "centroid": [10, 5, 5],
                          "point": [10, 8, 5], "surface_type": "cylinder",
                          "cylinder": {"origin": [10, 5, 0], "axis": [0, 0, 1], "radius": 3.0}})
    return topo


HOLE_WALL = face([1.0, 0.8, 0.5], 1.884955592153876, "Cylinder")


def test_delete_face_heal(make_bundle):
    """Fusion's Delete Face closes the gap with the faces around it (the fixture's through hole disappears and the
    body is whole again), so the step heals and does not grow the pick."""
    ctx = context(make_bundle, feature("DeleteFace", {}, [HOLE_WALL]), topology=hole_topology())
    (p,) = steps_of(ctx, "DeleteFace", ["face.delete"])
    assert p == {"name": "DeleteFace1", "body": "Body1", "faces": [[10.0, 8.0, 5.0]], "heal": True, "grow": False}


def test_delete_face_with_unreadable_picks_is_not_mapped(make_bundle):
    record = feature("DeleteFace", {"unreadable_picks": ["BRepFace"]}, [HOLE_WALL])
    with pytest.raises(NotMapped, match="read"):
        MAPPERS["DeleteFace"](context(make_bundle, record, topology=hole_topology()))


# --- Fillet -------------------------------------------------------------------------------------------------------

def test_fillet_one_constant_radius_set(make_bundle):
    ctx = context(make_bundle, fillet_feature(), [model_param("Radius", "fillet_r")] + USER)
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p == {"name": "Fillet1", "body": "Body1", "edges": [[0.0, 10.0, 5.0], [20.0, 10.0, 5.0], [20.0, 0.0, 5.0],
                                                                [0.0, 0.0, 5.0]],
                 "radius": "fillet_r", "type": "constant", "tangent_chain": True}


def test_fillet_radius_expression(make_bundle):
    """The radius is the expression of the feature's Radius parameter, with the user parameters it names."""
    ctx = context(make_bundle, fillet_feature([{"type": "ConstantRadiusFilletEdgeSet",
                                                "radius": expr("wall * 2", 0.4)}]),
                  [model_param("Radius", "wall * 2")] + USER)
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["radius"] == "wall * 2"


def test_fillet_radius_without_a_parameter_is_the_recorded_value(make_bundle):
    ctx = context(make_bundle, fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1.5 mm", 0.15)}]))
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["radius"] == "1.5 mm"


def test_fillet_edge_sets_become_one_step_each(make_bundle):
    sets = [{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)},
            {"type": "ConstantRadiusFilletEdgeSet", "radius": expr("2 mm", 0.2)}]
    picks = [edge(CORNERS[0], role="edges.0"), edge(CORNERS[1], role="edges.0"), edge(CORNERS[2], role="edges.1")]
    ctx = context(make_bundle, fillet_feature(sets, picks), [model_param("Radius", "1 mm")])
    first, second = steps_of(ctx, "Fillet", ["solid.fillet", "solid.fillet"])
    assert (first["radius"], len(first["edges"]), first["name"]) == ("1 mm", 2, "Fillet1")
    assert (second["radius"], len(second["edges"]), second["name"]) == ("2 mm", 1, "Fillet1 (2)")


def test_fillet_without_tangent_chain(make_bundle):
    ctx = context(make_bundle, fillet_feature(is_tangent_chain=False))
    (p,) = steps_of(ctx, "Fillet", ["solid.fillet"])
    assert p["tangent_chain"] is False


@pytest.mark.parametrize("record, reason", [
    (fillet_feature([{"type": "VariableRadiusFilletEdgeSet", "radius": None}]), "variable"),
    (fillet_feature([{"type": "ChordLengthFilletEdgeSet", "radius": expr("1 mm", 0.1)}]), "chord"),
    (fillet_feature([{"type": "ConstantRadiusFilletEdgeSet", "radius": None}]), "radius"),
    (fillet_feature(fillet_feature_type="FullRound"), "full round"),
    (fillet_feature(is_g2=True), "G2"),
    (fillet_feature(is_rolling_ball_corner=False), "setback"),
    (fillet_feature(sets=[]), "edge set"),
    (fillet_feature(picks=[]), "edge"),
    (fillet_feature(unreadable_picks=["BRepEdge"]), "read"),
    (fillet_feature(sets=[{"type": "ConstantRadiusFilletEdgeSet", "radius": expr("1 mm", 0.1)}] * 2), "edge set"),
])
def test_fillet_options_without_a_mapping_are_not_mapped(make_bundle, record, reason):
    with pytest.raises(NotMapped, match="(?i)" + reason):
        MAPPERS["Fillet"](context(make_bundle, record))


def test_fillet_edges_on_two_bodies_are_not_mapped(make_bundle):
    picks = [edge(CORNERS[0]), dict(edge(CORNERS[1]), body_token="t2")]
    ctx = context(make_bundle, fillet_feature(picks=picks))
    ctx.bodies.bind("t2", "Body2")
    ctx.session.topo["Body2"] = box_topology("Body2", Box(0, 0, 0, 20, 10, 10))
    with pytest.raises(NotMapped, match="more than one body"):
        MAPPERS["Fillet"](ctx)


# --- Shell --------------------------------------------------------------------------------------------------------

def test_shell_opens_the_picked_faces(make_bundle):
    ctx = context(make_bundle, shell_feature(), [model_param("innerThickness", "wall")] + USER)
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert p == {"name": "Shell1", "body": "Body1", "faces": [[10.0, 5.0, 10.0]], "thickness": "wall",
                 "direction": "inside", "tangent_chain": False}


def test_shell_outside_thickness_grows_outwards(make_bundle):
    ctx = context(make_bundle, shell_feature(inside=None, outside=expr("1.5 mm", 0.15)))
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert (p["direction"], p["thickness"]) == ("outside", "1.5 mm")


def test_shell_zero_inside_and_outside_thickness_counts_as_none(make_bundle):
    ctx = context(make_bundle, shell_feature(inside=expr("0 mm", 0.0), outside=expr("1.5 mm", 0.15)))
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert p["direction"] == "outside"


def test_shell_of_a_body_has_no_open_face(make_bundle):
    body = {"kind": "body", "token": BODY_TOKEN, "name": "Body1", "component": "Body", "role": "inputs"}
    ctx = context(make_bundle, shell_feature(picks=()))
    ctx.feature["picks"] = [body]
    (p,) = steps_of(ctx, "Shell", ["solid.shell"])
    assert p["faces"] == [] and p["body"] == "Body1"


@pytest.mark.parametrize("record, reason", [
    (shell_feature(outside=expr("1 mm", 0.1)), "both"),
    (shell_feature(shell_type="Rounded"), "rounded"),
    (shell_feature(inside=None), "thickness"),
    (shell_feature(inside=expr("0 mm", 0.0)), "thickness"),
    (shell_feature(shell_type=None), "shell type"),
    (shell_feature(read_errors=["outsideThickness: RuntimeError"]), "outside"),
    (shell_feature(unreadable_picks=["BRepFace"]), "read"),
    (shell_feature(picks=()), "input"),
])
def test_shell_options_without_a_mapping_are_not_mapped(make_bundle, record, reason):
    with pytest.raises(NotMapped, match="(?i)" + reason):
        MAPPERS["Shell"](context(make_bundle, record))


# --- picks: a point that snaps to the wrong entity falls back -------------------------------------------------------

@pytest.mark.parametrize("key, record, topology", [
    ("OffsetFaces", offset_feature(picks=(face([1.0, 0.5, 1.0], 9.0),)), None),
    ("Shell", shell_feature(picks=(face([1.0, 0.5, 1.0], 9.0),)), None),
    ("DeleteFace", feature("DeleteFace", {}, [face([1.0, 0.8, 0.5], 1.884955592153876, "Plane")]), hole_topology()),
    ("Fillet", fillet_feature(picks=[edge(CORNERS[0], 2.0)]), None),
])
def test_a_pick_that_snaps_to_the_wrong_entity_is_unresolved(make_bundle, key, record, topology):
    with pytest.raises(Unresolved):
        MAPPERS[key](context(make_bundle, record, topology=topology))


@pytest.mark.parametrize("key, record", [("OffsetFaces", offset_feature()), ("Shell", shell_feature()),
                                         ("Fillet", fillet_feature())])
def test_a_pick_on_a_body_that_is_not_in_solidcraft_is_unresolved(make_bundle, key, record):
    ctx = context(make_bundle, record)
    ctx.bodies.drop(BODY_TOKEN)
    with pytest.raises(Unresolved):
        MAPPERS[key](ctx)


# --- live ---------------------------------------------------------------------------------------------------------

def convert_fixture(name, cli):
    session = open_session(cli=cli)
    try:
        report = Report()
        convert(load_bundle(str(FIXTURES / (name + ".fusion-bundle"))), session, report, lambda *a: None)
        return report, session.measure()["bodies"]
    finally:
        session.close()


def status_of(report, index):
    return next(i for i in report.items if i["index"] == index)


@pytest.mark.solidcraft
def test_live_offset_faces(solidcraft_cli):
    """A 20 x 10 x 10 mm block, its top face pressed 3 mm up (the user parameter press): 2600 mm3."""
    report, bodies = convert_fixture("offset_faces", solidcraft_cli)
    item = status_of(report, 2)
    assert item["status"] == "converted" and not item["losses"], item
    assert bodies[0]["volume_mm3"] == pytest.approx(2600.0)


@pytest.mark.solidcraft
def test_live_delete_face(solidcraft_cli):
    """The through hole of Extrude2 is taken out again: the block is whole, 2000 mm3 with 6 faces."""
    report, bodies = convert_fixture("delete_face", solidcraft_cli)
    item = status_of(report, 4)
    assert item["status"] == "converted" and not item["losses"], item
    assert (bodies[0]["volume_mm3"], bodies[0]["faces"]) == (pytest.approx(2000.0), 6)


@pytest.mark.solidcraft
def test_live_fillet(solidcraft_cli):
    """The four vertical edges of the block are rounded with fillet_r (2 mm): 1965.66 mm3 with 10 faces."""
    report, bodies = convert_fixture("fillet", solidcraft_cli)
    item = status_of(report, 2)
    assert item["status"] == "converted" and not item["losses"], item
    assert (bodies[0]["volume_mm3"], bodies[0]["faces"]) == (pytest.approx(1965.66, rel=1e-4), 10)


@pytest.mark.solidcraft
def test_live_shell(solidcraft_cli):
    """The block is hollowed from its top face with a wall of 2 mm (the user parameter wall): 1232 mm3."""
    report, bodies = convert_fixture("shell", solidcraft_cli)
    item = status_of(report, 2)
    assert item["status"] == "converted" and not item["losses"], item
    assert bodies[0]["volume_mm3"] == pytest.approx(1232.0)


@pytest.mark.solidcraft
@pytest.mark.parametrize("name, parameter, value, volume", [
    ("offset_faces", "press", "5 mm", 3000.0),
    ("shell", "wall", "1 mm", 2000.0 - 18 * 8 * 9),
])
def test_live_feature_follows_its_user_parameter(solidcraft_cli, name, parameter, value, volume):
    """The converted feature uses the user parameter, so a new value moves the geometry."""
    session = open_session(cli=solidcraft_cli)
    try:
        convert(load_bundle(str(FIXTURES / (name + ".fusion-bundle"))), session, Report(), lambda *a: None)
        session.batch([{"command": "parameters.change", "params": {"name": parameter, "expression": value}}])
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(volume)
    finally:
        session.close()
