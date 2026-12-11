"""Arithmetic on 3D points and vectors held as lists of numbers."""

from __future__ import annotations

import math
from typing import List, Sequence


def sub(a: Sequence[float], b: Sequence[float]) -> List[float]:
    return [x - y for x, y in zip(a, b)]


def dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def norm(a: Sequence[float]) -> float:
    return math.sqrt(dot(a, a))


def unit(a: Sequence[float]) -> List[float]:
    """`a` scaled to length 1. A zero vector stays zero."""
    n = norm(a) or 1.0
    return [x / n for x in a]
