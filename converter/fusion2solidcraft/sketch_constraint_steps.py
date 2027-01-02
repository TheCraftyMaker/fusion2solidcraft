"""The sketch.constraint step of each Fusion constraint type."""

from __future__ import annotations

from typing import List, Optional, Tuple

from .sketch_state import Step
from .sketch_surfaces import SURFACE_CONSTRAINTS

_PAIR_CONSTRAINTS = {
    "coincident": "coincident",
    "perpendicular": "perpendicular",
    "parallel": "parallel",
    "tangent": "tangent",
    "smooth": "curvature",
    "concentric": "concentric",
    "collinear": "collinear",
    "midpoint": "midpoint",
}

# A Fusion constraint type that is another type on other entities.
_SAME_AS = {"horizontalpoints": "horizontal", "verticalpoints": "vertical", **SURFACE_CONSTRAINTS}


def _cmd(command: str, params: dict) -> Step:
    return {"command": command, "params": params}


def _axis_constraint(norm: str, refs: List[Tuple[str, bool]], names: List[str]) -> Optional[Step]:
    """A horizontal or vertical constraint on one line or on two points."""
    if len(names) == 1 and not refs[0][1]:
        return _cmd("sketch.constraint." + norm, {"line": names[0]})
    if len(names) == 2 and all(r[1] for r in refs):
        return _cmd("sketch.constraint." + norm, {"points": names})
    return None


def _pair_constraint(norm: str, names: List[str]) -> Optional[Step]:
    if len(names) != 2:
        return None
    return _cmd("sketch.constraint." + _PAIR_CONSTRAINTS[norm], {"a": names[0], "b": names[1]})


def _equal_constraint(names: List[str]) -> Optional[Step]:
    if len(names) < 2:
        return None
    if len(names) == 2:
        return _cmd("sketch.constraint.equal", {"a": names[0], "b": names[1]})
    return _cmd("sketch.constraint.equal", {"curves": names})


def constraint_step(norm: str, refs: List[Tuple[str, bool]]) -> Optional[Step]:
    """The step for a constraint of the normalized type `norm` on the entity references, or None when SolidCraft has no
    matching constraint."""
    norm = _SAME_AS.get(norm, norm)
    names = [r[0] for r in refs]
    n = len(names)
    if norm in ("horizontal", "vertical"):
        return _axis_constraint(norm, refs, names)
    if norm in _PAIR_CONSTRAINTS:
        return _pair_constraint(norm, names)
    if norm == "equal":
        return _equal_constraint(names)
    if norm == "polygon" and n >= 3:
        return _cmd("sketch.constraint.polygon", {"lines": names})
    if norm == "symmetry" and n == 3:
        return _cmd("sketch.constraint.symmetry", {"a": names[0], "b": names[1], "line": names[2]})
    if norm == "fix" and n >= 1:
        return _cmd("sketch.constraint.fix", {"entities": names, "fixed": True})
    return None
