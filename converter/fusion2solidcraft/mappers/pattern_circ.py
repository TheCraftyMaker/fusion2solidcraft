"""Circular Pattern as solid.pattern.circular, from its quantity, total angle and symmetric flag. The transforms of the
elements are not used: Fusion gives a circular element the turn of the next instance. The ids of the elements are the
numbers of the instances, from 0, which gives the suppressed ones.

The instances lie at `k * angle / (quantity - 1)`, or at `k * 360 / quantity` for a full turn. A symmetric pattern has the
angle as its whole span, with the original in the middle. For an even quantity Fusion puts one copy more on the negative
side, which SolidCraft has not. The angle turns about the direction of the recorded axis line."""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from ..context import FeatureContext, NotMapped, ensure_complete
from ..units import point_mm, rad_to_deg
from ..vectors import cross, dot, norm, unit
from .pattern_input import (angle_text, count_text, elements_of, input_params, instance_count, props, skipped_instances,
                            step)
from .pattern_layout import TOL_DEG, clean, close

COMMAND = "solid.pattern.circular"
AXES = {"X": [1.0, 0.0, 0.0], "Y": [0.0, 1.0, 0.0], "Z": [0.0, 0.0, 1.0]}


def _axis_letter(pick: Optional[dict], origin: Sequence[float], direction: Sequence[float]) -> Optional[str]:
    """X, Y or Z for an origin axis that is the axis of the pattern, named as Fusion names it (`X Axis` too)."""
    words = ((pick or {}).get("name") or "").split()
    if (pick or {}).get("kind") != "axis" or not words or len(words) > 2 or words[0].upper() not in AXES:
        return None
    if len(words) == 2 and words[1].lower() != "axis":
        return None
    letter = AXES[words[0].upper()]
    on_axis = norm(cross(origin, letter)) <= 1e-6
    return words[0].upper() if on_axis and dot(direction, letter) > 1 - 1e-9 else None


def _axis(ctx: FeatureContext, line: dict, direction: List[float], negate: bool):
    picks = [p for p in ctx.feature.get("picks", []) if p.get("role") == "axis"]
    letter = None if negate else _axis_letter(picks[0] if picks else None, line["origin_cm"], direction)
    if letter:
        return letter
    return {"origin": [clean(x) for x in point_mm(line["origin_cm"])], "dir": [clean(-x if negate else x) for x in direction]}


def _axis_line(p: dict) -> Tuple[dict, List[float]]:
    line = p.get("axis_line")
    if not isinstance(line, dict) or not norm(line.get("direction") or []) or len(line.get("origin_cm") or []) != 3:
        raise NotMapped("the add-in recorded no line for the axis of the pattern", COMMAND)
    return line, unit(line["direction"])


def _total_degrees(p: dict) -> float:
    record = p.get("total_angle")
    if not record or record.get("value") is None:
        raise NotMapped("the circular pattern records no total angle", COMMAND)
    total = rad_to_deg(record["value"])
    if close(total, 0.0, TOL_DEG) or abs(total) > 360.0 + TOL_DEG:
        raise NotMapped(f"the total angle of {total:g} deg is not a part of one turn", COMMAND)
    return total


def _skipped(elements: List[dict], symmetric: bool) -> List[int]:
    """The SolidCraft numbers of the suppressed instances (1 is the original), from the ids of the elements."""
    if not any(e.get("suppressed") for e in elements):
        return []
    ids = [e.get("id") for e in elements]
    if set(ids) != set(range(len(ids))):
        raise NotMapped("the ids of the elements are not the numbers of the instances, so the suppressed ones are not known",
                        COMMAND)
    return skipped_instances(elements, [1 + k for k in ids], symmetric)


def map_circular(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "circular pattern")
    p = props(ctx)
    copied = input_params(ctx, COMMAND)
    elements = elements_of(p)
    line, direction = _axis_line(p)
    count = instance_count(p.get("quantity"), elements)
    if count < 2:
        raise NotMapped("the pattern has one instance", COMMAND)
    total = _total_degrees(p)
    symmetric = bool(p.get("symmetric"))
    full = close(abs(total), 360.0, TOL_DEG)
    options: Dict[str, object] = {"axis": _axis(ctx, line, direction, negate=total < 0 and not full),
                                  "count": count_text(ctx, p["quantity"], count)}
    if not full:
        options["angle"] = angle_text(ctx, p["total_angle"])
        if symmetric:
            if count % 2 == 0:
                raise NotMapped("SolidCraft has no symmetric pattern with an even count and the original in place", COMMAND)
            options["alignment"] = "center"
    skipped = _skipped(elements, symmetric)
    if skipped:
        options["skip"] = skipped
    return step(ctx, COMMAND, copied, options, count)
