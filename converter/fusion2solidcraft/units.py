"""Unit conversion and expression text. Bundle values are centimeters and radians; SolidCraft takes millimeters and degrees."""

from __future__ import annotations

import ast
import math
import operator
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


_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_LENGTH_UNITS = (("mm", 0.1), ("cm", 1.0), ("in", 2.54))
_ANGLE_UNITS = (("deg", math.pi / 180.0), ("rad", 1.0))


def _evaluate(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _evaluate(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_evaluate(node.left), _evaluate(node.right))
    raise ValueError("not a plain arithmetic expression")


def formula_unit(text: str, value: float, angular: bool) -> Optional[str]:
    """The unit that makes the numbers-only formula `text` equal `value` (cm or rad), or None when no unit does.
    Fusion reads a unitless formula in the unit of the design, which the bundle does not record."""
    try:
        result = _evaluate(ast.parse(text.strip(), mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError):
        return None
    for unit, factor in _ANGLE_UNITS if angular else _LENGTH_UNITS:
        if result != 0 and math.isclose(result * factor, value, rel_tol=1e-6, abs_tol=1e-9):
            return unit
    return None
