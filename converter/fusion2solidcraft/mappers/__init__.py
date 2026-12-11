"""Feature mappers. MAPPERS maps a Fusion timeline type (as context.type_key gives it, `Extrude` for
`ExtrudeFeature`) to a function that takes a FeatureContext and returns the batch steps of that feature.

A mapper raises NotMapped(reason, suggestion) for a feature or option it cannot build, and picks.Unresolved for a pick
it cannot resolve. Both make the feature fall back. Each module adds its mappers in its own register(mappers).
"""

from typing import Callable, Dict, List, Optional

from ..context import FeatureContext, NotMapped, type_key
from . import body_ops, components, derive, emboss, extrude, face_ops, plane, split_body

Mapper = Callable[[FeatureContext], List[dict]]

MAPPERS: Dict[str, Mapper] = {}

for _module in (extrude, body_ops, split_body, face_ops, emboss, derive, components, plane):
    _module.register(MAPPERS)


def mapper_for(fusion_type: str) -> Optional[Mapper]:
    return MAPPERS.get(type_key(fusion_type))


__all__ = ["MAPPERS", "Mapper", "NotMapped", "mapper_for"]
