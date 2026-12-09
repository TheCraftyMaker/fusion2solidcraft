"""Helpers shared by the export modules. Nothing here imports adsk, so tests run with fake objects."""

ROOT_DESIGN_ID = "root"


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
