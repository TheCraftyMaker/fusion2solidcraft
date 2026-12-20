"""Helpers that the feature readers share. A failed read is recorded in the read_errors of the record."""
from .common import READ_ERRORS

# Fusion enum values by name. A value that is not in a table is written as the number.
OPERATION = {0: "Join", 1: "Cut", 2: "Intersect", 3: "NewBody", 4: "NewComponent"}


class Reader:
    """Reads attributes of one feature. A failed read is recorded in `errors` and does not stop the export."""

    def __init__(self):
        self.errors = []

    def get(self, obj, attr, convert=None):
        try:
            value = getattr(obj, attr)
            return convert(value) if convert and value is not None else value
        except READ_ERRORS as exc:
            self.errors.append("%s: %s" % (attr, type(exc).__name__))
            return None


def enum_of(table):
    return lambda value: table.get(int(value), int(value))


def expr(parameter):
    return {"expression": parameter.expression, "value": parameter.value}
