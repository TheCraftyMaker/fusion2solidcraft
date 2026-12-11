"""Helpers shared by the export modules. Nothing here imports adsk, so tests run with fake objects."""

import logging

log = logging.getLogger("fusion_bundle_export")

ROOT_DESIGN_ID = "root"

# What a Fusion property read raises: RuntimeError when Fusion cannot give the value, AttributeError when the object
# has no such property.
READ_ERRORS = (RuntimeError, AttributeError)


def member(rel):
    """Bundle member path of a file under the root design."""
    return "designs/%s/%s" % (ROOT_DESIGN_ID, rel)


def short_type(obj):
    """Fusion class name without namespace, from objectType ('adsk::fusion::Sketch' gives 'Sketch')."""
    return obj.objectType.split("::")[-1]


def iterate(collection):
    """Items of a Fusion collection (count and item(i)) or of a plain list."""
    if collection is None:
        return []
    if hasattr(collection, "item") and hasattr(collection, "count"):
        return [collection.item(i) for i in range(collection.count)]
    return list(collection)


def point(p):
    return [p.x, p.y, p.z]


def matrix(m):
    """16 numbers, row major, translation in elements 3, 7 and 11."""
    return list(m.asArray())


def native_token(body):
    """Token of the native body. A proxy (a body seen through an occurrence) has a different token."""
    native = getattr(body, "nativeObject", None)
    return (native or body).entityToken


def try_read(errors, what, read, default=None):
    """The value of read(), or the default when Fusion cannot give it. The cause is added to errors."""
    try:
        return read()
    except READ_ERRORS as exc:
        errors.append("%s: %s" % (what, type(exc).__name__))
        return default
