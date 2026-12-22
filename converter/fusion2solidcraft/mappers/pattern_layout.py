"""Where the instances of a rectangular pattern lie, read from the transforms of its elements.

A row is the set of positions along one direction. It has a count, an equal step, a side
(the copies lie on the positive or the negative side of the original) and an alignment (the original is at the start or
in the middle). The mapper sends the options that give this row again, so the positions are the ones that Fusion made.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from ..units import cm_to_mm
from ..vectors import dot, sub

TOL_MM = 1e-5
TOL_DEG = 1e-6


def clean(v: float) -> float:
    return round(v, 9) + 0.0


def close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


@dataclass(frozen=True)
class Row:
    """`count` positions `step` apart. With `sign` -1 the copies lie on the negative side, and `centered` puts the original
    in the middle. `positions()` are the positions that SolidCraft makes from these options, in the frame of the
    options. `observed()` gives them in the frame of the elements."""

    count: int
    step: float
    sign: int
    centered: bool

    def positions(self) -> List[float]:
        first = -(self.count - 1) / 2 * self.step if self.centered else 0.0
        return [first + k * self.step for k in range(self.count)]

    def observed(self) -> List[float]:
        return sorted(clean(self.sign * p) for p in self.positions())

    def index(self, value: float) -> int:
        """The step number of an observed position, from the original: 0 for the original."""
        k = round(self.sign * value / self.step)
        return k + (self.count - 1) // 2 if self.centered else k


def classify(values: Sequence[float], tol: float) -> Optional[Row]:
    """The row of these positions, or None when they are not equally spaced from the original, to one side or around it."""
    found: List[float] = []
    for v in sorted(values):
        if not found or v - found[-1] > tol:
            found.append(v)
    n = len(found)
    if n == 1:
        return Row(1, 0.0, 1, False)
    step = (found[-1] - found[0]) / (n - 1)
    if any(not close(b - a, step, tol) for a, b in zip(found, found[1:])):
        return None
    if close(found[0], 0.0, tol):
        return Row(n, step, 1, False)
    if close(found[-1], 0.0, tol):
        return Row(n, step, -1, False)
    if n % 2 == 1 and close(found[0], -found[-1], tol):
        return Row(n, step, 1, True)
    return None


def list_text(values: Sequence[float]) -> str:
    return ", ".join("%.6g" % clean(v) for v in values)


def translations_mm(elements: Sequence[dict]) -> List[List[float]]:
    return [[cm_to_mm(e["transform"][i]) for i in (3, 7, 11)] for e in elements]


def grid_coordinates(vectors: Sequence[Sequence[float]], directions: Sequence[Sequence[float]]) -> Optional[List[Tuple[float, ...]]]:
    """Each vector as steps along the one or two directions. None when a vector does not lie in their plane, or the two
    directions are parallel."""
    if len(directions) == 1:
        d = directions[0]
        coords = [(dot(v, d) / dot(d, d),) for v in vectors]
        rebuilt = [[c[0] * x for x in d] for c in coords]
    else:
        d1, d2 = directions
        g11, g12, g22 = dot(d1, d1), dot(d1, d2), dot(d2, d2)
        det = g11 * g22 - g12 * g12
        if abs(det) < 1e-12:
            return None
        coords = []
        for v in vectors:
            r1, r2 = dot(v, d1), dot(v, d2)
            coords.append(((r1 * g22 - r2 * g12) / det, (g11 * r2 - g12 * r1) / det))
        rebuilt = [[c[0] * a + c[1] * b for a, b in zip(d1, d2)] for c in coords]
    if any(max(abs(x) for x in sub(v, r)) > TOL_MM for v, r in zip(vectors, rebuilt)):
        return None
    return coords
