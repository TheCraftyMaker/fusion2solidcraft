"""The constraints and dimensions of a bundle sketch as SolidCraft steps on the entities that the build drew."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .params import ParamMap
from .report import SKETCH_CONSTRAINT_DROPPED
from .sketch_geometry import norm_type
from .sketch_offsets import Offset
from .sketch_state import SketchIds, SketchSteps, Step
from .sketch_values import FormulaSteps, dimension_value
from .units import is_formula

_PAIR_CONSTRAINTS = {
    "coincident": "coincident",
    "perpendicular": "perpendicular",
    "parallel": "parallel",
    "tangent": "tangent",
    "smooth": "tangent",
    "concentric": "concentric",
    "collinear": "collinear",
    "midpoint": "midpoint",
}

# The sketch.dimension type of each Fusion dimension type. "auto" leaves the type out, so SolidCraft picks it.
_DIMENSION_KINDS = {
    "diameter": "diameter",
    "radius": "radius",
    "radial": "radius",
    "angular": "angle",
    "angle": "angle",
    "horizontal": "horizontal",
    "vertical": "vertical",
    "linear": "auto",
    "aligned": "auto",
    "offset": "auto",
    "offsetcurves": "auto",
    "distance": "auto",
}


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
    names = [r[0] for r in refs]
    n = len(names)
    if norm in ("horizontal", "vertical"):
        return _axis_constraint(norm, refs, names)
    if norm in _PAIR_CONSTRAINTS:
        return _pair_constraint(norm, names)
    if norm == "equal":
        return _equal_constraint(names)
    if norm == "symmetry" and n == 3:
        return _cmd("sketch.constraint.symmetry", {"a": names[0], "b": names[1], "line": names[2]})
    if norm == "fix" and n >= 1:
        return _cmd("sketch.constraint.fix", {"entities": names, "fixed": True})
    return None


class ConstraintMapper:
    """Adds the constraint and dimension steps of a sketch to `out`, after its curves and points are drawn. A constraint
    or dimension that does not map becomes a loss."""

    def __init__(self, out: SketchSteps, ids: SketchIds, offsets: Dict[int, Offset], params: ParamMap,
                 formulas: Optional[FormulaSteps] = None):
        self.out, self.ids, self.offsets, self.params = out, ids, offsets, params
        self.formulas = formulas or FormulaSteps()

    def map_sketch(self, sketch: dict) -> None:
        for ci, con in enumerate(sketch["constraints"]):
            self._constraint(ci, con)
        # A made offset uses its distance dimension, and so does the loss of an offset whose dimension lists no curves.
        used = {off.distance_index for off in self.offsets.values() if off.ok or not off.distance["entities"]}
        for di, dim in enumerate(sketch["dimensions"]):
            if di not in used:
                self._dimension(dim)

    def _constraint(self, ci: int, con: dict) -> None:
        norm = norm_type(con["type"])
        if norm == "offset":
            off = self.offsets.get(ci)
            if off is None:
                self._drop(con, "the offset has no distance dimension that can be told from the others")
            elif not off.ok:
                self._drop_offset(con, off)
            return
        refs = self.ids.refs(con["entities"])
        if refs is None:
            self._drop(con, "an entity is not in the sketch")
            return
        step = constraint_step(norm, refs)
        if step is None:
            self._drop(con, "SolidCraft has no matching constraint")
        else:
            self.out.add(step)

    def _drop_offset(self, con: dict, off: Offset) -> None:
        """One loss for an offset that is drawn as recorded: it names the constraint and the distance dimension. A
        dimension that lists its curves is still mapped as a plain dimension, so only one without entities goes here."""
        dim = off.distance
        tail = f" and its {dim['type']} dimension {dim['expression']} were" if not dim["entities"] else " was"
        self.out.loss(
            SKETCH_CONSTRAINT_DROPPED,
            f"sketch constraint {con['type']} on {', '.join(con['entities'])}{tail} not mapped: {off.reason}; "
            "its curves are drawn as Fusion recorded them",
            "Add the offset in SolidCraft if the sketch must stay constrained.",
        )

    def _drop(self, con: dict, why: str) -> None:
        self.out.loss(
            SKETCH_CONSTRAINT_DROPPED,
            f"sketch constraint {con['type']} on {', '.join(con['entities'])} was not mapped: {why}",
            "Add the constraint in SolidCraft if the sketch must stay constrained.",
        )

    def _dimension(self, dim: dict) -> None:
        norm = norm_type(dim["type"])
        refs = self.ids.refs(dim["entities"]) if dim["entities"] else None
        value = dimension_value(dim, self.params) if norm in _DIMENSION_KINDS else None
        if norm not in _DIMENSION_KINDS or refs is None or value is None:
            self.out.loss(
                SKETCH_CONSTRAINT_DROPPED,
                f"sketch dimension {dim['type']} on {', '.join(dim['entities']) or 'no entity'} was not mapped",
                "Add the dimension in SolidCraft if the sketch must stay dimensioned.",
            )
            return
        entities = [r[0] for r in refs]
        value = self._formula_value(dim, norm, entities, value)
        params: Dict[str, object] = {"entities": entities, "value": value}
        if _DIMENSION_KINDS[norm] != "auto":
            params["type"] = _DIMENSION_KINDS[norm]
        self.out.add({"command": "sketch.dimension", "params": params})

    def _formula_value(self, dim: dict, norm: str, entities: List[str], value: object) -> object:
        """The value of the step. A formula that SolidCraft refused before gives the recorded value, with a loss."""
        if not is_formula(dim["expression"].strip()):
            return value
        recorded = dimension_value(dim, self.params, recorded=True)
        key = (tuple(entities), value)
        if recorded == value:
            return value
        if key in self.formulas.refused:
            self.out.loss(
                SKETCH_CONSTRAINT_DROPPED,
                f"SolidCraft refused the formula {value} of the sketch dimension {dim['type']} on {', '.join(dim['entities'])}: "
                f"{self.formulas.refused[key]}; the recorded value {recorded} is used instead",
                "Edit the dimension in SolidCraft if it must keep its formula.",
            )
            return recorded
        self.formulas.recorded[key] = recorded
        return value
