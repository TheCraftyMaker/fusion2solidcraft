"""The definition of a construction plane, axis or point: the method, the entities it uses as picks, and its expressions.

Fusion gives each construction item a definition object whose class names the method, for example
ConstructionPlaneOffsetDefinition. Its properties are read as they come, so the same code serves every method: a model
parameter becomes an expression, a face, edge, vertex, plane, axis or point becomes a pick whose role is the property
name, and a number, flag or string goes to `values`."""
import re

from .common import short_type
from .export_picks import PICK_ERRORS, as_list, pick_reader

CONSTRUCTION_KINDS = ("ConstructionPlane", "ConstructionAxis", "ConstructionPoint")

# Properties that belong to the API object and not to the method. A parent* property gives the item itself.
_SKIP = {"objectType", "entityToken", "isValid", "classType", "this", "thisown"}
_METHOD = re.compile(r"^Construction(?:Plane|Axis|Point)(.*?)(?:Definition)?$")


def method_name(definition):
    """ConstructionPlaneOffsetDefinition gives Offset."""
    name = short_type(definition)
    match = _METHOD.match(name)
    return match.group(1) if match and match.group(1) else name


def _is_expression(value):
    return hasattr(value, "expression") and hasattr(value, "value")


def _is_entity(value):
    return hasattr(value, "objectType") or (hasattr(value, "item") and hasattr(value, "count"))


def read_construction(reader, entity):
    """(properties, picks, unreadable) of a construction plane, axis or point.

    properties holds `definition` unless the definition did not read. unreadable lists the type names of entities that
    have no pick record."""
    definition = reader.get(entity, "definition")
    if definition is None:
        return {}, [], []
    expressions, values, picks, unreadable = {}, {}, [], []
    for name in sorted(n for n in dir(definition) if not n.startswith(("_", "parent")) and n not in _SKIP):
        value = reader.get(definition, name)
        if value is None or callable(value):
            continue
        try:
            if _is_expression(value):
                expressions[name] = {"expression": value.expression, "value": value.value}
            elif isinstance(value, (bool, int, float, str)):
                values[name] = value
            elif _is_entity(value):
                for item in as_list(value):
                    _add_pick(picks, unreadable, item, name)
        except PICK_ERRORS as exc:
            reader.errors.append("%s: %s" % (name, type(exc).__name__))
    record = {"type": short_type(definition), "method": method_name(definition), "expressions": expressions,
              "values": values}
    return {"definition": record}, picks, unreadable


def _add_pick(picks, unreadable, item, role):
    kind = short_type(item)
    read = pick_reader(kind)
    if read is None:
        unreadable.append(kind)
        return
    try:
        picks.append(read(item, role))
    except PICK_ERRORS:
        unreadable.append(kind)

