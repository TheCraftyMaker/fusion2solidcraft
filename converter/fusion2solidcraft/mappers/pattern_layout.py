"""Where the instances of a rectangular or circular pattern lie, read from the transforms of its elements.

A row is the set of positions along one direction, or of angles about one axis. It has a count, an equal step, a side
(the copies lie on the positive or the negative side of the original) and an alignment (the original is at the start or
in the middle). The mapper sends the options that give this row again, so the positions are the ones that Fusion made.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from ..units import cm_to_mm
from ..vectors import dot, sub

TOL_MM = 1e-5
TOL_DEG = 1e-6
TOL_CM = 1e-6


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


def rotation_degrees(transform: Sequence[float], origin_cm: Sequence[float], axis: Sequence[float]) -> Optional[float]:
    """The angle in (-180, 180] that the element turns about the axis (a unit vector, through `origin_cm`), or None when the
    transform is not a turn about that axis."""
    m = transform
    rot = [[m[0], m[1], m[2]], [m[4], m[5], m[6]], [m[8], m[9], m[10]]]
    moved = [dot(row, axis) for row in rot]
    if any(not close(a, b, 1e-6) for a, b in zip(moved, axis)):
        return None
    shift = [m[3], m[7], m[11]]
    fixed = [o - dot(row, origin_cm) for o, row in zip(origin_cm, rot)]
    if any(not close(a, b, TOL_CM) for a, b in zip(shift, fixed)):
        return None
    sine = 0.5 * dot([rot[2][1] - rot[1][2], rot[0][2] - rot[2][0], rot[1][0] - rot[0][1]], axis)
    cosine = (rot[0][0] + rot[1][1] + rot[2][2] - 1.0) / 2.0
    return clean(math.degrees(math.atan2(sine, cosine)))


def full_turn(angles: Sequence[float]) -> bool:
    """True when the angles are the n equal parts of a turn, in either direction."""
    n = len(angles)
    if n < 2:
        return False
    step = 360.0 / n
    found = set()
    for a in angles:
        k = round((a % 360.0) / step) % n
        if not close(a, k * step - 360.0 * round((k * step - a) / 360.0), TOL_DEG):
            return False
        found.add(k)
    return len(found) == n
