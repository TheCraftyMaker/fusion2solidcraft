"""Replays one sketch item in SolidCraft, and builds it again with what SolidCraft refused until it takes the steps."""

from __future__ import annotations

import copy
import logging
from typing import Dict, List, Optional

from .mcp_client import McpError, McpServerExited, McpTimeout
from .offset_check import batch_checked
from .report import FEATURE_NOT_SUPPORTED, SKETCH_CONSTRAINT_DROPPED, Loss
from .session import StepFailed
from .sketch_values import FormulaSteps
from .sketch_state import free_sketch_name
from .sketch_offsets import OffsetKey, OffsetSteps, offset_key
from .sketch_sources import source_resolves
from .sketch_text import centre_texts, link_ids
from .sketches import sketch_build

log = logging.getLogger(__name__)
MAX_SKETCH_RENAMES = 50


def replay_sketch(state, item) -> List[Loss]:
    """Build the sketch item in SolidCraft and record it in `state`, the ConversionState. Returns the
    losses of the sketch. A sketch that does not build loses only itself: the features that use it fall back."""
    run = _SketchRun(state, item)
    while True:
        try:
            run.build()
        except Exception as err:  # pylint: disable=broad-exception-caught
            # The mapper broke on data it did not expect. Only this sketch is lost, and the traceback goes to the log.
            log.exception("timeline item %d (%s): the sketch mapper failed", item.index, item.name)
            return run.failed(f"{type(err).__name__}: {err}")
        try:
            results = run.run_steps()
        except _SketchRefused as err:
            return run.failed(err.reason)
        if results is not None:
            return run.finish(results)


class _SketchRefused(Exception):
    """SolidCraft refused a sketch step that no retry can fix."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class _SketchRun:
    """One sketch item replayed in SolidCraft: its steps, and what changes in them after SolidCraft refuses a step."""

    def __init__(self, state, item):
        self.state, self.item = state, item
        self.sketch = _resolved_sketch(state, item)
        self.fusion_name = self.sketch["name"]
        self.name = self.sketch["name"] = free_sketch_name(state, self.fusion_name)
        self.refused: Dict[OffsetKey, str] = {}  # each offset step that is drawn as recorded, and why
        self.counts: Dict[OffsetKey, int] = {}  # the number of curves that Fusion recorded for each offset step
        self.formulas = FormulaSteps({}, {})  # the dimension formulas that SolidCraft refused, and those that the build sends
        self.dropped_steps: List[dict] = []
        self.curve_ids: Dict[str, str] = {}
        self.steps: List[dict] = []
        self.built: List[Loss] = []  # what the mapper itself leaves out
        self.extra: List[Loss] = []  # what SolidCraft refused, on top of that
        self.dropped = False
        self.renames = 0

    def _body(self, token: str) -> Optional[str]:
        bodies = self.state.bodies
        return bodies.sc_name(token) if bodies.has(token) else None

    def build(self) -> None:
        """Map the sketch again with what SolidCraft refused so far. Nothing changes when the mapper raises."""
        self.sketch["name"] = self.name
        self.counts.clear()
        self.formulas.recorded.clear()
        built, built_losses, ids = sketch_build(self.item.index, self.sketch, self.state.params, self._body,
                                                OffsetSteps(self.refused, self.counts, self.formulas))
        self.curve_ids.clear()
        self.curve_ids.update(ids)
        built = [s for s in built if s not in self.dropped_steps]
        self.steps = built + [{"command": "sketch.solve", "params": {"sketch": self.name}}]
        self.built = built_losses

    def failed(self, why: str) -> List[Loss]:
        return _sketch_failed(self.state, self.item, self.built + self.extra, self.name, why)

    def run_steps(self) -> Optional[list]:
        """Run the steps until SolidCraft takes them. Returns the results, or None when the steps must be built
        again. Raises _SketchRefused when no retry can help."""
        while True:
            try:
                results, wrong = batch_checked(self.state.session, self.steps, self.counts)
            except StepFailed as err:
                step = self.steps[err.step] if 0 <= err.step < len(self.steps) else None
                command = step["command"] if step else "?"
                if self._rename(command, err) or self._refuse_offset(command, step, err) or self._refuse_formula(command, step, err):
                    return None
                if self._drop_constraint(command, step, err):
                    continue  # the same steps without the refused one: no new build
                raise _SketchRefused(f"step {command}: {err.message}") from err
            except (McpServerExited, McpTimeout):
                raise
            except McpError as err:
                raise _SketchRefused(str(err)) from err
            if wrong is None:
                return results
            key, made = wrong
            self.refused[key] = f"SolidCraft made {made} curves where Fusion recorded {self.counts[key]}"
            return None

    def _rename(self, command: str, err: StepFailed) -> bool:
        """SolidCraft already has a feature of this name, such as the sketch that it made for an extrude of a body
        face: take the next free name."""
        if command != "sketch.create" or "is called" not in err.message or self.renames >= MAX_SKETCH_RENAMES:
            return False
        self.state.sketch_names.add(self.name)
        self.renames += 1
        self.name = free_sketch_name(self.state, self.fusion_name)
        return True

    def _refuse_offset(self, command: str, step: Optional[dict], err: StepFailed) -> bool:
        """SolidCraft cannot make this offset (its curves would cross): draw the curves as Fusion has them."""
        if command != "sketch.offset" or offset_key(step["params"]) in self.refused:
            return False
        self.refused[offset_key(step["params"])] = f"SolidCraft refused sketch.offset: {err.message}"
        return True

    def _refuse_formula(self, command: str, step: Optional[dict], err: StepFailed) -> bool:
        """SolidCraft cannot read the formula of this dimension: send the value that Fusion recorded."""
        if command != "sketch.dimension" or step is None:
            return False
        key = (tuple(step["params"]["entities"]), step["params"]["value"])
        fresh = key in self.formulas.recorded and key not in self.formulas.refused
        if fresh:
            self.formulas.refused[key] = err.message
        return fresh

    def _drop_constraint(self, command: str, step: Optional[dict], err: StepFailed) -> bool:
        """Leave out the first constraint or dimension that SolidCraft refuses, and record the loss."""
        if self.dropped or not (command.startswith("sketch.constraint.") or command == "sketch.dimension"):
            return False
        self.dropped = True
        self.extra.append(Loss(SKETCH_CONSTRAINT_DROPPED, self.item.index,
                               f"SolidCraft refused {command} {step['params']}: {err.message}",
                               "Add the constraint in SolidCraft if the sketch must stay constrained."))
        self.dropped_steps.append(step)
        self.steps = self.steps[: err.step] + self.steps[err.step + 1:]
        return True

    def finish(self, results: list) -> List[Loss]:
        """Record the built sketch in the state and return its losses."""
        state, index, name = self.state, self.item.index, self.name
        losses = self.built + self.extra
        state.sketches[index] = name
        state.sketch_names.add(name)
        problem = centre_texts(state.session, name, self.steps, results)
        if problem:
            state.warnings.append(f"timeline item {index} ({self.fusion_name}): the text stays where SolidCraft centred "
                                  f"its advance width: {problem}")
        feature_id = results[0].get("sketch") if results and isinstance(results[0], dict) else None
        if isinstance(feature_id, int) and not isinstance(feature_id, bool):
            state.sketch_refs[index] = (feature_id, link_ids(self.curve_ids, self.steps, results))
        if name != self.fusion_name:
            state.warnings.append(f"timeline item {index} ({self.fusion_name}): the sketch is called {name} in "
                                  "SolidCraft, because SolidCraft or an earlier sketch already uses its name")
        solved = results[-1] if results and isinstance(results[-1], dict) else {}
        dof = solved.get("dof")
        if isinstance(dof, (int, float)) and dof > 0:
            losses.append(Loss(SKETCH_CONSTRAINT_DROPPED, index,
                               f"the sketch {name} has {dof:g} degrees of freedom left in SolidCraft",
                               "Add constraints or dimensions in SolidCraft if the sketch must be fully constrained."))
        return losses


def _resolved_sketch(state, item) -> dict:
    """A copy of the sketch record in which each curve projected from an edge that SolidCraft cannot find, or whose
    SolidCraft edge has other ends than the curve, is a reference curve."""
    sketch = copy.deepcopy(state.bundle.sketch(item.index))
    ctx = state.context(item.index, {})
    for curve in sketch["curves"]:
        source = curve.get("projected_from")
        if isinstance(source, dict) and source.get("kind") == "edge" and not source_resolves(ctx, source, curve, sketch["transform"]):
            curve["projected_from"] = None
            curve["reference"] = True
    return sketch


def _sketch_failed(state, item, losses: List[Loss], name: str, why: str) -> List[Loss]:
    state.sketches[item.index] = None
    state.sketch_refs.pop(item.index, None)
    losses.append(Loss(FEATURE_NOT_SUPPORTED, item.index, f"the sketch {name} could not be built: {why}",
                       "The features that use this sketch fall back."))
    return losses
