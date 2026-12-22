"""The end conditions of a loft, as the forms that solid.loft has for them.

An end is a continuity and a leave. A point section takes its end as a tip."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from ..context import NotMapped
from ..units import rad_to_deg

SUGGESTION = "solid.loft"
FREE = "LoftFreeEndCondition"
CONTINUITY = {"LoftTangentEndCondition": "g1", "LoftSmoothEndCondition": "g2"}
TIPS = {"LoftPointSharpEndCondition": "pointed", "LoftPointTangentEndCondition": "tangent"}
MAX_LEAVE_DEG, MAX_STRENGTH = 85.0, 3.0

# One way to state an end in SolidCraft: its continuity, and its leave.
End = Tuple[str, Optional[dict]]
PLAIN_END: End = ("g0", None)

def _weight(condition: dict) -> float:
    return condition.get("weight", {}).get("value", 1.0)


def _direction_forms(condition: dict) -> List[End]:
    """Fusion's angle is measured from the normal of the section's plane. SolidCraft has no such angle: g1 leaves square
    to the plane, and `leave` turns the loft against the free loft, outwards for a positive angle."""
    weight, angle = _weight(condition), rad_to_deg(condition.get("angle", {}).get("value", 0.0))
    if not 0 < weight < MAX_STRENGTH:
        raise NotMapped(f"the direction end has the weight {weight:g}, and SolidCraft's strength is below {MAX_STRENGTH:g}",
                        SUGGESTION)
    if abs(angle) > MAX_LEAVE_DEG:
        raise NotMapped(f"the direction end has the angle {angle:g} deg, and SolidCraft's is within {MAX_LEAVE_DEG:g} deg",
                        SUGGESTION)
    if not math.isclose(angle, 0.0, abs_tol=1e-9):
        return [("g0", {"angle": angle, "strength": weight}), ("g0", {"angle": -angle, "strength": weight})]
    forms: List[End] = [("g1", None), ("g0", {"angle": 0.0, "strength": weight})]
    return forms if math.isclose(weight, 1.0) else forms[::-1]


def end_forms(section: Dict[str, object], condition: Optional[dict]) -> List[End]:
    """The ways to state the end condition of the first or the last section. A tip goes into the section."""
    kind = condition["type"] if condition else FREE
    if "point" in section:
        if kind == "LoftPointTangentEndCondition" and not math.isclose(_weight(condition), 1.0):
            raise NotMapped(f"a tangent point end with the weight {_weight(condition):g}: SolidCraft's tip has no weight",
                            SUGGESTION)
        if kind == FREE or kind in TIPS:
            section["tip"] = TIPS.get(kind, "pointed")
            return [PLAIN_END]
    elif kind == FREE:
        return [PLAIN_END]
    elif kind in CONTINUITY:
        return [(CONTINUITY[kind], None)]
    elif kind == "LoftDirectionEndCondition":
        return _direction_forms(condition)
    raise NotMapped(f"the end condition {kind} has no mapping", SUGGESTION)


def end_params(ends: Tuple[End, End]) -> Dict[str, object]:
    params: Dict[str, object] = {}
    continuity = [end[0] for end in ends]
    leave = [end[1] for end in ends]
    if continuity != ["g0", "g0"]:
        params["continuity"] = continuity
    if leave != [None, None]:
        params["leave"] = leave
    return params
