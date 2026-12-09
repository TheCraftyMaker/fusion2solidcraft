"""Loss records for the conversion report."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

FEATURE_NOT_SUPPORTED = "fusion/feature.not-supported"
FEATURE_GEOMETRY_DIFFERS = "fusion/feature.geometry-differs"
SELECTION_UNRESOLVED = "fusion/selection.unresolved"
SKETCH_CONSTRAINT_DROPPED = "fusion/sketch.constraint-dropped"
DERIVE_BASE_BODY = "fusion/derive.base-body"
BUNDLE_INCOMPLETE = "fusion/bundle.incomplete"
BUNDLE_UNHEALTHY = "fusion/bundle.unhealthy"


@dataclass(frozen=True)
class Loss:
    """Something that did not convert exactly. `index` is the timeline index of the item."""

    code: str
    index: int
    message: str
    suggestion: Optional[str] = None
