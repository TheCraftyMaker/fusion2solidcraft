"""Circular Pattern as solid.pattern.circular. Each element turns about the recorded axis line by an angle. A full turn
needs no `angle`. A partial arc includes both ends, and its angle goes out only when its value gives the span of the elements."""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from ..context import FeatureContext, NotMapped, ensure_complete
from ..units import point_mm, rad_to_deg
from ..vectors import cross, dot, norm, unit
from .pattern_input import angle_text, count_text, elements_of, input_params, props, skipped_instances, step
from .pattern_layout import TOL_DEG, Row, classify, clean, close, full_turn, list_text, rotation_degrees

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


def _angle_fields(ctx: FeatureContext, p: dict, row: Row) -> Dict[str, str]:
    record = p.get("total_angle")
    if not record or record.get("value") is None:
        raise NotMapped("the circular pattern records no total angle", COMMAND)
    total = abs(rad_to_deg(record["value"]))
    span = row.step * (row.count - 1)
    if close(span, total, TOL_DEG):
        return {"angle": angle_text(ctx, record)}
    if row.centered and close(span, 2 * total, TOL_DEG):
        return {"angle": angle_text(ctx, record, doubled=True)}
    given = Row(row.count, total / (row.count - 1), row.sign, row.centered)
    raise NotMapped(f"the elements turn by {list_text(row.observed())} deg, but the total angle of {total:g} deg gives "
                    f"{list_text(given.observed())} deg", COMMAND)


def _partial_row(angles: List[float]) -> Tuple[Optional[Row], List[float]]:
    """The row of a partial arc and its angles. The angles of the elements are in (-180, 180], so an arc past half a turn
    is found again with the angles taken in [0, 360) or in (-360, 0]."""
    candidates = [angles, [a % 360.0 for a in angles], [(a % 360.0) - 360.0 if a % 360.0 else 0.0 for a in angles]]
    for candidate in candidates:
        row = classify(candidate, TOL_DEG)
        if row is not None and row.count == len(candidate):
            return row, candidate
    return None, angles


def map_circular(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "circular pattern")
    p = props(ctx)
    copied = input_params(ctx, COMMAND)
    elements = elements_of(p)
    line, direction = _axis_line(p)
    angles = [rotation_degrees(e["transform"], line["origin_cm"], direction) for e in elements]
    if any(a is None for a in angles):
        raise NotMapped("the elements do not turn about the axis of the pattern", COMMAND)
    n = len(angles)
    if n < 2:
        raise NotMapped("the pattern has one instance", COMMAND)
    options: Dict[str, object] = {}
    if full_turn(angles):
        row = Row(n, 360.0 / n, 1, False)
        instances = [1 + round((a % 360.0) / row.step) % n for a in angles]
    else:
        row, angles = _partial_row(angles)
        if row is None or row.count != n:
            raise NotMapped(f"the elements turn by {list_text(sorted(angles))} deg, which are not equally spaced from the "
                            "original, on one side of it or around it", COMMAND)
        instances = [1 + row.index(a) for a in angles]
        options.update(_angle_fields(ctx, p, row))
        if row.centered:
            options["alignment"] = "center"
    options["axis"] = _axis(ctx, line, direction, row.sign < 0)
    options["count"] = count_text(ctx, p.get("quantity"), n, row.centered)
    skipped = skipped_instances(elements, instances, row.centered)
    if skipped:
        options["skip"] = skipped
    return step(ctx, COMMAND, copied, options, n)
