"""Rectangular Pattern as solid.pattern.rectangular. The positions of the elements along the two directions give each
row (count, step, side, alignment). The distance options go out only when their value gives that step."""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..vectors import norm, unit
from .pattern_input import (count_text, elements_of, input_params, length_text, props, skipped_instances, step,
                            value_mm)
from .pattern_layout import TOL_MM, Row, classify, clean, close, grid_coordinates, list_text, translations_mm

COMMAND = "solid.pattern.rectangular"


def _direction(p: dict, word: str) -> Optional[List[float]]:
    vector = p.get("direction_" + word)
    if vector is None:
        return None
    if not isinstance(vector, list) or len(vector) != 3 or not norm(vector):
        raise NotMapped(f"the direction {word} of the pattern is not a vector")
    return unit(vector)


def _distance_fields(ctx: FeatureContext, p: dict, word: str, number: int, row: Row) -> Dict[str, str]:
    """The options that give the step of the row: spacing, or the extent of the instances."""
    kind = p.get("distance_type")
    ensure_named("distance type", kind, COMMAND)
    if kind not in ("Spacing", "Extent"):
        raise NotMapped(f"the distance type {kind} has no mapping", COMMAND)
    record = p.get("distance_" + word)
    distance = value_mm(record, "distance")
    span = row.step * (row.count - 1)
    if kind == "Spacing" and close(row.step, distance, TOL_MM):
        return {f"spacing{number}": length_text(ctx, record, "distance")}
    whole, doubled = close(span, distance, TOL_MM), row.centered and close(span, 2 * distance, TOL_MM)
    if kind == "Extent" and (whole or doubled):
        extent = length_text(ctx, record, "distance")
        return {f"distance{number}": "count_extent", f"extent{number}": extent if whole else f"2 * ({extent})"}
    step_given = distance if kind == "Spacing" else distance / (row.count - 1)
    given = Row(row.count, step_given, row.sign, row.centered)
    raise NotMapped(f"the elements put the instances at {list_text(row.observed())} mm along direction {word}, but the "
                    f"{kind.lower()} of {distance:g} mm puts them at {list_text(given.observed())} mm", COMMAND)


def _rows(p: dict, elements: List[dict]) -> Tuple[List[Tuple[str, List[float], Row, int]], list]:
    """(word, unit direction, row, column) of each direction, and the coordinates of each element along them."""
    first = _direction(p, "one")
    if first is None:
        raise NotMapped("the rectangular pattern records no first direction", COMMAND)
    second = _direction(p, "two")
    words = [("one", first)] + ([("two", second)] if second is not None else [])
    coords = grid_coordinates(translations_mm(elements), [d for _, d in words])
    if coords is None:
        raise NotMapped("the elements move off the directions of the pattern, or its two directions are parallel", COMMAND)
    rows = []
    for column, (word, vector) in enumerate(words):
        values = [c[column] for c in coords]
        row = classify(values, TOL_MM)
        if row is None:
            raise NotMapped(f"the elements put the instances at {list_text(sorted(values))} mm along direction {word}, which "
                            "are not equally spaced from the original, on one side of it or around it", COMMAND)
        rows.append((word, vector, row, column))
    return rows, coords


def _mixed(steps: Tuple[int, ...], counts: Sequence[int]) -> int:
    """The number of an instance from its step along each direction: the last direction counts fastest."""
    number = 0
    for k, n in zip(steps, counts):
        number = number * n + k
    return number


def map_rectangular(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "rectangular pattern")
    p = props(ctx)
    copied = input_params(ctx, COMMAND)
    elements = elements_of(p)
    rows, coords = _rows(p, elements)
    used = [r for r in rows if r[2].count > 1]
    if not used:
        raise NotMapped("the pattern has one instance", COMMAND)
    steps = [tuple(row.index(c[column]) for _, _, row, column in used) for c in coords]
    counts = [row.count for _, _, row, _ in used]
    if len(set(steps)) != len(elements) or len(elements) != _product(counts):
        raise NotMapped("the elements are not a full grid of the counts that the pattern has", COMMAND)
    options: Dict[str, object] = {}
    for number, (word, vector, row, _) in enumerate(used, 1):
        options[f"dir{number}"] = [clean(row.sign * x) for x in vector]
        options[f"count{number}"] = count_text(ctx, p.get("quantity_" + word), row.count, row.centered)
        options.update(_distance_fields(ctx, p, word, number, row))
        if row.centered:
            options["alignment" if number == 1 else "alignment2"] = "center"
    skipped = skipped_instances(elements, [1 + _mixed(s, counts) for s in steps], any(r[2].centered for r in used))
    if skipped:
        options["skip"] = skipped
    return step(ctx, COMMAND, copied, options, len(elements))


def _product(counts: Sequence[int]) -> int:
    total = 1
    for n in counts:
        total *= n
    return total
