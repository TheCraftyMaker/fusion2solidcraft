"""Loads the schema files in schema/ and checks a JSON value against the JSON Schema subset that they use."""
import json
import re
from importlib import resources

_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "null": lambda v: v is None,
}


def load_schema(name):
    """The schema of a bundle member: schema/<name>.schema.json. The feature schema is joined with schema/features/."""
    schema = _read_json(resources.files(__package__).joinpath("schema", "%s.schema.json" % name))
    if name != "feature":
        return schema
    folder = resources.files(__package__).joinpath("schema", "features")
    parts = [_read_json(f) for f in sorted(folder.iterdir(), key=lambda f: f.name) if f.name.endswith(".schema.json")]
    return join_feature_schema(schema, parts)


def join_feature_schema(base, parts):
    """The base feature schema with one anyOf branch for each part, so that each feature type pins its own properties.

    A part is {"feature_type": "Extrude", "properties": <schema>, "definitions": {...}}. Its properties schema becomes the
    definition `<feature_type in snake case>_properties`. The first branch lets every type that has no part pass."""
    joined = dict(base)
    definitions = dict(base.get("definitions", {}))
    branches = []
    for part in parts:
        kind = part["feature_type"]
        name = re.sub(r"(?<!^)(?=[A-Z])", "_", kind).lower() + "_properties"
        for key, value in {name: part["properties"], **part.get("definitions", {})}.items():
            if key in definitions:
                raise ValueError("The definition %s of the feature type %s is defined twice." % (key, kind))
            definitions[key] = value
        branches.append({"properties": {"type": {"enum": [kind]}, "properties": {"$ref": "#/definitions/" + name}}})
    known = [part["feature_type"] for part in parts]
    joined["definitions"] = definitions
    joined["anyOf"] = [{"properties": {"type": {"not": {"enum": known}}}}] + branches
    return joined


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate(value, schema, path="$", root=None):
    """Check value against the schema subset in schema/: type, enum, required, properties, items, minItems, maxItems,
    anyOf, not and local $ref ("#/definitions/name").

    Returns a list of error strings, empty when the value is valid."""
    root = schema if root is None else root
    if "$ref" in schema:
        return validate(value, _ref_target(root, schema["$ref"]), path, root)
    errors = _combinator_errors(value, schema, path, root) or _type_errors(value, schema, path)
    if errors:
        return errors
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %r is not one of %s" % (path, value, schema["enum"]))
    errors.extend(_object_errors(value, schema, path, root))
    errors.extend(_array_errors(value, schema, path, root))
    return errors


def _ref_target(root, ref):
    """The schema that a local $ref ("#/definitions/name") points to."""
    target = root
    for part in ref[2:].split("/"):
        target = target[part]
    return target


def _combinator_errors(value, schema, path, root):
    if "anyOf" in schema:
        failures = [validate(value, sub, path, root) for sub in schema["anyOf"]]
        if all(failures):
            return ["%s: matches none of the %d allowed shapes (%s)" % (path, len(failures), "; ".join(f[0] for f in failures))]
    if "not" in schema and not validate(value, schema["not"], path, root):
        return ["%s: %r is not allowed here" % (path, value)]
    return []


def _type_errors(value, schema, path):
    wanted = schema.get("type")
    if wanted is None:
        return []
    names = wanted if isinstance(wanted, list) else [wanted]
    if any(_TYPES[n](value) for n in names):
        return []
    return ["%s: expected %s" % (path, " or ".join(names))]


def _object_errors(value, schema, path, root):
    if not isinstance(value, dict):
        return []
    errors = ["%s: missing %s" % (path, key) for key in schema.get("required", []) if key not in value]
    for key, sub in schema.get("properties", {}).items():
        if key in value:
            errors.extend(validate(value[key], sub, "%s.%s" % (path, key), root))
    return errors


def _array_errors(value, schema, path, root):
    if not isinstance(value, list):
        return []
    errors = []
    if len(value) < schema.get("minItems", 0):
        errors.append("%s: fewer than %d items" % (path, schema["minItems"]))
    if len(value) > schema.get("maxItems", len(value)):
        errors.append("%s: more than %d items" % (path, schema["maxItems"]))
    if "items" in schema:
        for n, element in enumerate(value):
            errors.extend(validate(element, schema["items"], "%s[%d]" % (path, n), root))
    return errors
