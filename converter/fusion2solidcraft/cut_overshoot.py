"""A cut whose tool ends exactly on the far face of the body: SMLib refuses it ("keeps faces that bound no material").

The tool goes OVERSHOOT_MM further, once. Beyond the far face is empty, so the result is the cut that Fusion made.
The check against Fusion's result runs on the new result, so a tool that cut more than it should falls back.
"""

from __future__ import annotations

import copy
from typing import List, Optional

from .context import FeatureContext
from .feature_steps import FeatureFailed
from .report import FEATURE_NOT_SUPPORTED

OVERSHOOT_MM = 0.05
REFUSAL = "keeps faces that bound no material"


def distance_value(ctx: FeatureContext) -> float:
    """The signed distance (cm) of the first side of the extrude, or 0 when the Fusion record gives none."""
    extent = (ctx.feature.get("properties") or {}).get("extent_one")
    distance = extent.get("distance") if isinstance(extent, dict) else None
    value = distance.get("value") if isinstance(distance, dict) else None
    return value if isinstance(value, (int, float)) else 0.0


def longer_cut_steps(ctx: FeatureContext, steps: List[dict], failed: FeatureFailed) -> Optional[List[dict]]:
    """The steps with every one-sided cut longer by OVERSHOOT_MM, or None when the refusal is another one, the feature is
    not a one-sided distance cut, or the Fusion record gives no direction of the distance."""
    if failed.code != FEATURE_NOT_SUPPORTED or REFUSAL not in failed.message:
        return None
    value = distance_value(ctx)
    if value == 0:
        return None
    longer = copy.deepcopy(steps)
    sign = "-" if value < 0 else "+"
    changed = False
    for step in longer:
        params = step["params"]
        if step["command"] == "solid.extrude" and params.get("operation") == "cut" and isinstance(params.get("distance"), str) \
                and not any(k in params for k in ("distance2", "through_all", "direction")):
            params["distance"] = f"({params['distance']}) {sign} {OVERSHOOT_MM:g} mm"
            changed = True
    return longer if changed else None


def lengthened_note(_failed: FeatureFailed) -> str:
    return ("SMLib refused the cut because its tool ends exactly on a face of the "
            f"body, so the tool is {OVERSHOOT_MM:g} mm longer")
