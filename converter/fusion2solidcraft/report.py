"""Loss records and the conversion report."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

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


CONVERTED = "converted"
FALLBACK = "fallback"
SKETCH = "sketch"
SUPPRESSED = "suppressed"
STATUSES = (CONVERTED, FALLBACK, SKETCH, SUPPRESSED)


class Report:
    """One entry per timeline item: `converted` (rebuilt and its check passed), `fallback` (Fusion's bodies were
    imported), `sketch`, or `suppressed` (the item is suppressed in Fusion: it is built in SolidCraft and suppressed there,
    and nothing is checked, because Fusion gives no result for it). `final_check` holds the compare with
    export.step. `warnings` names conversion rules that the bundle turned off."""

    def __init__(self) -> None:
        self.items: List[dict] = []
        self.final_check: Optional[dict] = None
        self.error: Optional[str] = None
        self.warnings: List[str] = []

    def item(self, index: int, name: str, status: str, losses: List[Loss]) -> None:
        if status not in STATUSES:
            raise ValueError(f"unknown item status {status!r}")
        self.items.append({"index": index, "name": name, "status": status, "losses": list(losses)})

    def counts(self) -> Dict[str, int]:
        return {s: sum(1 for i in self.items if i["status"] == s) for s in STATUSES}

    def efficiency(self) -> float:
        """The items that converted and passed their check, divided by all items."""
        return self.counts()[CONVERTED] / len(self.items) if self.items else 0.0

    def solid_efficiency(self) -> float:
        """The same, divided by the items that are neither sketches nor suppressed, to compare with tools that count only those."""
        counts = self.counts()
        solid = counts[CONVERTED] + counts[FALLBACK]
        return counts[CONVERTED] / solid if solid else 0.0

    def to_json(self) -> dict:
        data = {
            "items": [dict(i, losses=[asdict(loss) for loss in i["losses"]]) for i in self.items],
            "counts": self.counts(),
            "efficiency": self.efficiency(),
            "solid_efficiency": self.solid_efficiency(),
            "final_check": self.final_check,
            "warnings": list(self.warnings),
        }
        if self.error is not None:
            data["error"] = self.error
        return data

    def write(self, path: str) -> None:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(self.to_json(), handle, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
