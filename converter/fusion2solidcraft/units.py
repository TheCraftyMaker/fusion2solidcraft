"""Unit conversion and expression text. Bundle values are centimeters and radians; SolidCraft takes millimeters and degrees."""

from __future__ import annotations

import math
import re
from typing import Dict, List, Optional

_NUMBER = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_UNITLESS = ("", "ul")


def _clean(v: float) -> float:
    return round(v, 9) + 0.0


def cm_to_mm(v: float) -> float:
    return _clean(v * 10.0)


def point_mm(p_cm: List[float]) -> List[float]:
    return [cm_to_mm(c) for c in p_cm]


def rad_to_deg(v: float) -> float:
    return _clean(math.degrees(v))


def is_number(text: str) -> bool:
    return bool(_NUMBER.match(text.strip()))


def unit_for_parameter(unit: Optional[str]) -> str:
    """The unit string that `parameters.add` takes: empty for a unitless parameter."""
    return "" if unit is None or unit in _UNITLESS else unit


def expression(expr: str, unit: str, names: Optional[Dict[str, str]] = None) -> str:
    """Write a Fusion expression for a SolidCraft field that has no unit of its own.

    A plain number takes the unit of its parameter, because SolidCraft reads a bare number in a feature field as mm.
    Parameter names are kept, or renamed through `names`. Unit words (mm, in, deg) stay as they are.
    """
    text = expr.strip()
    if is_formula(text):
        return with_unit(text, unit)
    if not names:
        return text
    return _IDENT.sub(lambda m: names.get(m.group(0), m.group(0)) if not _after_digit(text, m.start()) else m.group(0), text)


# Unicode word characters, because SolidCraft accepts names such as "épaisseur".
_IDENT = re.compile(r"[^\W\d]\w*")


def _after_digit(text: str, pos: int) -> bool:
    """True when an identifier-like run is the tail of a number such as the `e3` in `1e3`."""
    return pos > 0 and (text[pos - 1].isdigit() or text[pos - 1] == ".")


_LITERAL = re.compile(r"(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def identifiers(expr: str) -> List[str]:
    return [m.group(0) for m in _IDENT.finditer(expr) if not _after_digit(expr, m.start())]


def is_formula(expr: str) -> bool:
    """True for an expression of numbers and operators only, with no parameter name and no unit word."""
    stripped = _LITERAL.sub("", expr)
    return bool(expr.strip()) and not re.search(r"[^\W\d_]", stripped)


def with_unit(text: str, unit: str) -> str:
    """Give a numbers-only expression the unit of its parameter, as Fusion reads it."""
    if unit in _UNITLESS:
        return text
    return f"{text} {unit}" if is_number(text) else f"({text}) {unit}"
