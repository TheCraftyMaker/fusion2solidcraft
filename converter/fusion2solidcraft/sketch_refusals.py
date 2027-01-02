"""What SolidCraft refused of one sketch, and what the next build does without."""

from __future__ import annotations

from typing import Dict, List, Optional

from .report import SKETCH_CONSTRAINT_DROPPED, Loss
from .session import StepFailed
from .sketch_offsets import OffsetKey, OffsetSteps, offset_key
from .sketch_state import Step
from .sketch_values import FormulaSteps

MAX_DROPPED = 8  # each dropped constraint costs a new run of the sketch steps
NOT_PARALLEL = "expected an angle, got a length"
DETERMINED = "already determined"


class Refusals:
    """The refused steps of a sketch. `reasons` has each offset, pattern or other optional step that the build leaves out, by
    its key. `losses` has the constraints and dimensions that the sketch lost."""

    def __init__(self, index: int):
        self.index = index
        self.reasons: Dict[OffsetKey, str] = {}
        self.counts: Dict[OffsetKey, int] = {}  # the number of curves that Fusion recorded for each offset step
        self.formulas = FormulaSteps({}, {})
        self.losses: List[Loss] = []
        self.join = True
        self._instead: List[tuple] = []  # each refused constraint step, and the step in its place or None

    def for_build(self) -> OffsetSteps:
        self.counts.clear()
        self.formulas.recorded.clear()
        return OffsetSteps(self.reasons, self.counts, self.formulas, self.join)

    def applied(self, steps: List[Step]) -> List[Step]:
        """The steps with each refused constraint left out or replaced."""
        for refused, instead in self._instead:
            steps = [instead if step == refused else step for step in steps if instead is not None or step != refused]
        return steps

    def full(self) -> bool:
        return len(self.losses) >= MAX_DROPPED

    def lose(self, step: Step, why: str) -> None:
        self.losses.append(Loss(SKETCH_CONSTRAINT_DROPPED, self.index, f"SolidCraft refused {step['command']} {step['params']}: {why}",
                                "Add the constraint in SolidCraft if the sketch must stay constrained."))

    def build_again(self, step: Step, optional: List[tuple], err: StepFailed) -> bool:
        """True when a new build can do without the refused step: it draws the curves of an offset or a pattern as Fusion has
        them, leaves an optional step out, or sends the value of a dimension formula."""
        key = offset_key(step["params"]) if step["command"] == "sketch.offset" else next((k for s, k in optional if s is step), None)
        if key is not None:
            fresh = key not in self.reasons
            self.reasons.setdefault(key, f"SolidCraft refused {step['command']}: {err.message}")
            return fresh
        asks_other = DETERMINED in err.message or NOT_PARALLEL in err.message
        return step["command"] == "sketch.dimension" and not asks_other and self._refuse_formula(step, err)

    def _refuse_formula(self, step: Step, err: StepFailed) -> bool:
        key = (tuple(step["params"]["entities"]), step["params"].get("value"))
        fresh = key in self.formulas.recorded and key not in self.formulas.refused
        if fresh:
            self.formulas.refused[key] = err.message
        return fresh

    def drop(self, step: Step, err: StepFailed) -> bool:
        """Do without a refused constraint or dimension, or with a weaker one in its place."""
        command = step["command"]
        if self.full() or not (command.startswith("sketch.constraint.") or command == "sketch.dimension"):
            return False
        self._instead.append((step, self.replacement(step, err)))
        return True

    def replacement(self, step: Step, err: StepFailed) -> Optional[Step]:
        """The step in the place of a refused constraint or dimension, or None. A weaker step, or none, is a loss."""
        if step["command"] == "sketch.dimension" and NOT_PARALLEL in err.message:
            instead = _from_first_start(step)
            if instead is not None:
                return instead
        self.lose(step, err.message)
        return _weaker(step, err)

    def of_built_sketch(self) -> List[Loss]:
        """The losses of a sketch that SolidCraft built."""
        if self.join:
            return self.losses
        return self.losses + [Loss(SKETCH_CONSTRAINT_DROPPED, self.index, "the sketch does not build with its curve ends joined, so "
                                   "the ends that are one point in Fusion are separate points",
                                   "Add coincident constraints in SolidCraft if the ends must stay together.")]

    def unjoin(self) -> bool:
        """Start again with the curve ends apart, when the sketch does not build with the ends joined."""
        if not self.join:
            return False
        self.join = False
        self.losses.clear()
        self._instead.clear()
        return True


def _from_first_start(step: Step) -> Optional[Step]:
    """The distance between two lines, measured from the start of the first one. SolidCraft reads a dimension between lines
    that are not parallel to the solver precision as an angle."""
    ends = step["params"]["entities"]
    if len(ends) != 2 or "." in ends[0]:
        return None
    return {"command": step["command"], "params": {**step["params"], "entities": [f"{ends[0]}.start", ends[1]]}}


def _weaker(step: Step, err: StepFailed) -> Optional[Step]:
    """A tangent constraint for a curvature constraint, a driven dimension for one that the other constraints determine, or
    None."""
    command, params = step["command"], step["params"]
    if command == "sketch.constraint.curvature":
        return {"command": "sketch.constraint.tangent", "params": params}
    if command == "sketch.dimension" and DETERMINED in err.message and not params.get("driven"):
        return {"command": command, "params": {**{k: v for k, v in params.items() if k != "value"}, "driven": True}}
    return None
