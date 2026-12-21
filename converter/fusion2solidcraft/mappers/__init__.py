"""Feature mappers. MAPPERS maps a Fusion timeline type (as context.type_key gives it, `Extrude` for
`ExtrudeFeature`) to a function that takes a FeatureContext and returns the batch steps of that feature.

A mapper raises NotMapped(reason, suggestion) for a feature or option it cannot build, and picks.Unresolved for a pick
it cannot resolve. Both make the feature fall back. Each module adds its mappers in its own register(mappers).
A new module in this folder that has register(mappers) is found without any other change. A module without
register is a helper and is not registered.
"""

import importlib
import pkgutil
from typing import Callable, Dict, List, Optional

from ..context import FeatureContext, NotMapped, type_key

Mapper = Callable[[FeatureContext], List[dict]]


def build(path, package: str) -> Dict[str, Mapper]:
    """Imports each module of the package at `path` and collects what its register(mappers) adds."""
    found: Dict[str, Mapper] = {}
    for info in sorted(pkgutil.iter_modules(path), key=lambda m: m.name):
        register = getattr(importlib.import_module("%s.%s" % (package, info.name)), "register", None)
        if register is None:
            continue
        added: Dict[str, Mapper] = {}
        register(added)
        twice = sorted(set(added) & set(found))
        if twice:
            raise ValueError("The feature type %s is registered twice." % ", ".join(twice))
        found.update(added)
    return found


MAPPERS: Dict[str, Mapper] = build(__path__, __name__)


def mapper_for(fusion_type: str) -> Optional[Mapper]:
    return MAPPERS.get(type_key(fusion_type))


__all__ = ["MAPPERS", "Mapper", "NotMapped", "build", "mapper_for"]
