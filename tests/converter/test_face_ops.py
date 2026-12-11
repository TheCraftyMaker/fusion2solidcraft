import pytest

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.mappers import MAPPERS, mapper_for
from fusion2solidcraft.picks import Unresolved
from face_ops_support import (
    BODY_TOKEN,
    CORNERS,
    FIXTURES,
    TYPES,
    context,
    edge,
    face,
    feature,
    fillet_feature,
    hole_topology,
    offset_feature,
    shell_feature,
)


def test_face_ops_are_registered_by_their_timeline_type():
    for type_ in TYPES:
        assert mapper_for(type_) is MAPPERS[type_]
        assert mapper_for(type_ + "Feature") is MAPPERS[type_]
        assert mapper_for("adsk::fusion::" + type_ + "Feature") is MAPPERS[type_]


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
