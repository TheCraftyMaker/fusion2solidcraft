"""The constraints and dimensions of a bundle sketch as SolidCraft steps on the entities that the build drew."""

from __future__ import annotations

from typing import Dict, List, NamedTuple, Optional, Tuple

from .params import ParamMap
from .report import SKETCH_CONSTRAINT_DROPPED
from .sketch_constraint_steps import constraint_step
from .sketch_dimensions import DIMENSION_KINDS, far_edges, orientation
from .sketch_entities import curve_with_midpoint, polygon_lines
from .sketch_geometry import norm_type
from .sketch_offsets import Offset
from .sketch_patterns import KINDS as PATTERNS, Pattern
from .sketch_state import SketchIds, SketchSteps
from .sketch_surfaces import surface_key
from .sketch_values import FormulaSteps, dimension_value
from .units import is_formula

class Made(NamedTuple):
    """What the curve steps of a build made besides plain curves: its offsets and patterns by constraint index, and the
    projected line of each surface by `surface_key`, or the reason why there is none."""

    offsets: Dict[int, Offset]
    patterns: Dict[int, Pattern]
    lines: Dict[tuple, Tuple[Optional[str], str]]


class ConstraintMapper:
    """Adds the constraint and dimension steps of a sketch to `out`, after its curves and points are drawn. A constraint
    or dimension that does not map becomes a loss. One on a curve whose id shows only in the built sketch goes to `late`."""

    def __init__(self, out: SketchSteps, ids: SketchIds, made: Made, params: ParamMap, formulas: Optional[FormulaSteps] = None):
        self.out, self.ids, self.made, self.params = out, ids, made, params
        self.formulas = formulas or FormulaSteps()
        self.sketch: dict = {}
        self.late: List[Tuple[str, int]] = []

    def map_sketch(self, sketch: dict) -> None:
        self.sketch = sketch
        for ci, con in enumerate(sketch["constraints"]):
            self._constraint(ci, con)
        # A made offset uses its distance dimension, and so does the loss of an offset whose dimension lists no curves.
        used = {off.distance_index for off in self.made.offsets.values() if off.ok or not off.distance["entities"]}
        for di, dim in enumerate(sketch["dimensions"]):
            if di not in used:
                self._dimension(di, dim)

    def map_late(self, out: SketchSteps) -> None:
        """Map what waited for the built sketch, now that `ids` knows its curves."""
        self.out, waiting, self.late = out, self.late, []
        self.ids.pending.clear()
        for kind, index in waiting:
            (self._constraint if kind == "constraints" else self._dimension)(index, self.sketch[kind][index])

    def _constraint(self, ci: int, con: dict) -> None:
        norm = norm_type(con["type"])
        if norm == "offset":
            off = self.made.offsets.get(ci)
            if off is None:
                self._drop(con, "the offset has no distance dimension that can be told from the others")
            elif not off.ok:
                self._drop_offset(con, off)
            return
        if norm in PATTERNS:
            reason = self.made.patterns[ci].reason
            if reason:
                self._drop(con, f"{reason}; its curves are drawn as Fusion recorded them")
            return
        entities = self._entities(norm, con["entities"])
        if self.ids.waits(entities) and self.ids.refs(entities) is None:
            self.late.append(("constraints", ci))
            return
        refs, why = self._with_surface(con, self.ids.refs(entities))
        if refs is None:
            self._drop(con, why)
            return
        step = constraint_step(norm, refs)
        if step is None:
            self._drop(con, "SolidCraft has no matching constraint")
        else:
            self.out.add(step)

    def _entities(self, norm: str, entities: List[str]) -> List[str]:
        """The entities that the step names. A polygon lists its corners and SolidCraft takes its sides. A midpoint can list
        its curve under a token that no curve of the record has, and then the place of the point tells the curve."""
        if norm == "polygon":
            return polygon_lines(entities, self.sketch) or entities
        if norm == "midpoint" and len(entities) == 2 and self.ids.ref(entities[1]) is None and not self.ids.waits(entities):
            return [entities[0], curve_with_midpoint(entities[0], self.sketch) or entities[1]]
        return entities

    def _with_surface(self, record: dict, refs):
        """The references with the projected line of the surface that the record names, and why there are none."""
        if refs is None:
            return None, "an entity is not in the sketch"
        if "surface" not in record:
            return refs, ""
        line, why = self.made.lines[surface_key(record["surface"])]
        return (None if line is None else [*refs, (line, False)]), why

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

    def _dimension(self, di: int, dim: dict) -> None:
        norm = norm_type(dim["type"])
        if dim["entities"] and self.ids.waits(dim["entities"]) and self.ids.refs(dim["entities"]) is None:
            self.late.append(("dimensions", di))
            return
        refs, why = self._with_surface(dim, self.ids.refs(dim["entities"]) if dim["entities"] else None)
        params = None
        if refs is not None:
            params, why = self._dimension_params(dim, norm, [r[0] for r in refs])
        if params is None:
            self.out.loss(
                SKETCH_CONSTRAINT_DROPPED,
                f"sketch dimension {dim['type']} on {', '.join(dim['entities']) or 'no entity'} was not mapped: {why}",
                "Add the dimension in SolidCraft if the sketch must stay dimensioned.",
            )
            return
        self.out.add({"command": "sketch.dimension", "params": params})

    def _dimension_params(self, dim: dict, norm: str, entities: List[str]) -> Tuple[Optional[dict], str]:
        """The step parameters, or None and the reason."""
        if norm not in DIMENSION_KINDS:
            return None, "SolidCraft has no matching dimension"
        params: Dict[str, object] = {"entities": entities}
        if dim.get("driven"):
            params["driven"] = True
        else:
            value = dimension_value(dim, self.params)
            if value is None:
                return None, "it has no value"
            params["value"] = self._formula_value(dim, norm, entities, value)
        if DIMENSION_KINDS[norm] != "auto":
            params["type"] = DIMENSION_KINDS[norm]
        direction = orientation(dim, self.sketch)
        if direction is not None:
            params["orientation"] = direction
        if norm == "tangentdistance":
            far = far_edges(dim, self.sketch)
            if far is None:
                return None, "its value does not show which edges it measures"
            if far:
                params["far"] = [self.ids.ref(e)[0] for e in far]
        return params, ""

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
