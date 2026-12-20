"""One module for each feature type. A module has register(readers) and adds the reader and the pick fields of its type.

A new module in this folder is found without any other change. Modules whose name starts with _ are not registered."""
import importlib
import pkgutil


class Readers:
    """What the feature modules register: a property reader and the pick fields, by feature type."""

    def __init__(self):
        self.properties = {}
        self.pick_fields = {}

    def add(self, kind, read=None, picks=None):
        """Registers the type. `read(reader, entity)` returns the property record, and `picks` lists the
        (attribute, role) pairs of the entities that the type picks. Each is optional."""
        if kind in self.properties or kind in self.pick_fields:
            raise ValueError("The feature type %s is registered twice." % kind)
        if read is not None:
            self.properties[kind] = read
        if picks:
            self.pick_fields[kind] = list(picks)


def build():
    readers = Readers()
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if not info.name.startswith("_"):
            importlib.import_module("%s.%s" % (__name__, info.name)).register(readers)
    return readers


_READERS = build()
PROPERTIES = _READERS.properties
PICK_FIELDS = _READERS.pick_fields
