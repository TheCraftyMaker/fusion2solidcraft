"""The regions of one sketch that the profile picks of a feature name, as the sketch, profiles and exact_regions fields."""

from __future__ import annotations

from typing import Dict, List

from .context import FeatureContext, NotMapped
from .picks import resolve_profile


def sketch_regions(ctx: FeatureContext, picks: List[dict], feature: str, suggestion: str) -> Dict[str, object]:
    """The fields for the profile picks of `feature` (such as "extrude"). The picks must all lie in one sketch that SolidCraft built."""
    sketches = {p.get("sketch_index") for p in picks}
    if len(sketches) != 1:
        raise NotMapped(f"the {feature} uses profiles of more than one sketch", f"one solid.{feature} per sketch")
    index = sketches.pop()
    name = ctx.sketches.get(index)
    if name is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", suggestion)
    return {"sketch": name, "profiles": [resolve_profile(ctx, p) for p in picks], "exact_regions": True}
