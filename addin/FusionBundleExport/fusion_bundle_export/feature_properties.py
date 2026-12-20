"""The API properties of one feature, by feature type. The readers are in features/, one module for each type."""
from .feature_reading import Reader
from .features import PROPERTIES

__all__ = ["Reader", "PROPERTIES", "read_properties"]


def read_properties(reader, kind, entity):
    """The property record of a feature of the given type, or an empty one for a type with no reader."""
    return PROPERTIES[kind](reader, entity) if kind in PROPERTIES else {}
