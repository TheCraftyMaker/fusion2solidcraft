"""The value that a sketch dimension sends to SolidCraft: its expression, or the value that Fusion recorded."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from .params import ParamMap
from .sketch_geometry import norm_type
from .units import cm_to_mm, formula_unit, is_formula, rad_to_deg

_LENGTH_DIMENSIONS = ("diameter", "radius", "radial", "linear", "offset", "offsetcurves", "horizontal", "vertical", "aligned",
                      "distance", "ellipsemajorradius", "ellipseminorradius", "concentriccircle", "tangentdistance",
                      "lineardiameter", "distancebetweenpointandsurface", "distancebetweenlineandplanarsurface")


def _recorded_value(dim: dict, norm: str) -> Optional[str]:
    """The value that Fusion recorded, with a unit."""
    if "value" not in dim:
        return None
    if norm in ("angular", "angle"):
        return f"{rad_to_deg(dim['value'])} deg"
    if norm in _LENGTH_DIMENSIONS:
        return f"{cm_to_mm(dim['value'])} mm"
    return None


def dimension_value(dim: dict, params: ParamMap, recorded: bool = False) -> Optional[object]:
    """The value of a dimension for SolidCraft: its expression, with the unit that Fusion read into a numbers-only formula.
    The recorded value with a unit stands in when `recorded` is true, or when no unit fits the formula. None when
    neither works."""
    expr = dim["expression"].strip()
    norm = norm_type(dim["type"])
    if not is_formula(expr):
        return params.convert(expr)
    value = _recorded_value(dim, norm)
    unit = None if recorded or value is None else formula_unit(expr, dim["value"], norm in ("angular", "angle"))
    return params.convert(expr, unit) if unit else value


DimensionKey = Tuple[Tuple[str, ...], object]


class FormulaSteps:
    """The sketch.dimension steps of one sketch build whose value is a formula, by the entities and value of the step.
    `refused` holds the steps that SolidCraft refused, each with its reason: the build gives them the recorded value.
    `recorded` receives the recorded value of each formula step that the build makes."""

    def __init__(self, refused: Optional[Dict[DimensionKey, str]] = None,
                 recorded: Optional[Dict[DimensionKey, object]] = None):
        self.refused: Dict[DimensionKey, str] = refused if refused is not None else {}
        self.recorded: Dict[DimensionKey, object] = recorded if recorded is not None else {}
