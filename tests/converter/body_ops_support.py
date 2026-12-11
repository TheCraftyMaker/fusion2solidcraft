"""Records of the five body operations, the context that their mappers get, and their steps."""

from pathlib import Path

from fusion2solidcraft.bundle import _load_schema, load_bundle, validate
from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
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


def bodymap(*tokens):
    bodies = BodyMap()
    for t in tokens:
        bodies.bind(t, "Body" + t[1:])
    return bodies


def context(make_bundle, feature, result=None, sketch=None, **fields):
    """The context of a feature after Sketch1. `fields` are keywords of feature_context (bodies, session, params,
    sketch_refs)."""
    path = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, feature["name"], feature["type"])],
                       features={1: feature}, sketches={0: sketch or rect_sketch(0)},
                       results={1: result} if result is not None else None)
    fields.setdefault("sketch_refs", {})
    return feature_context(load_bundle(path), 1, sketches={0: "Sketch1"}, **fields)


def mapped(ctx, kind):
    return MAPPERS[kind](ctx)


def one_step(ctx, kind, command):
    steps = mapped(ctx, kind)
    assert [s["command"] for s in steps] == [command]
    return steps[0]["params"]
