"""Replays one sketch item in SolidCraft, and builds it again with what SolidCraft refused until it takes the steps."""

from __future__ import annotations

import logging
from typing import List, Optional

from .mcp_client import McpError, McpServerExited, McpTimeout
from .offset_check import batch_checked
from .report import FEATURE_NOT_SUPPORTED, SKETCH_CONSTRAINT_DROPPED, Loss
from .session import StepFailed
from .sketch_late import LATE_GUARD, add_late, find_waiting, map_late
from .sketch_refusals import Refusals
from .sketch_sources import resolved_sketch
from .sketch_state import free_sketch_name
from .sketch_text_fit import fit_texts, link_ids
from .sketches import SketchBuild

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
        self.sketch = resolved_sketch(state, item)
        self.fusion_name = self.sketch["name"]
        self.name = self.sketch["name"] = free_sketch_name(state, self.fusion_name)
        self.refusals = Refusals(item.index)
        self.made: SketchBuild
        self.steps: List[dict] = []
        self.built: List[Loss] = []  # what the mapper itself leaves out
        self.renames = 0

    def _body(self, token: str) -> Optional[str]:
        bodies = self.state.bodies
        return bodies.sc_name(token) if bodies.has(token) else None

    def build(self) -> None:
        """Map the sketch again with what SolidCraft refused so far. Nothing changes when the mapper raises."""
        self.sketch["name"] = self.name
        made = SketchBuild(self.item.index, self.sketch, self.state.params, self._body, self.refusals.for_build())
        made.build()
        self.made = made
        self.steps = self.refusals.applied(made.out.steps) + [{"command": "sketch.solve", "params": {"sketch": self.name}}]
        self.built = made.out.losses

    def failed(self, why: str) -> List[Loss]:
        return _sketch_failed(self.state, self.item, self.built + self.refusals.losses, self.name, why)

    def run_steps(self) -> Optional[list]:
        """Run the steps until SolidCraft takes them. Returns the results, or None when the steps must be built
        again. Raises _SketchRefused when no retry can help."""
        while True:
            try:
                return self._guarded_try()
            except StepFailed as err:
                if self._must_build_again(err):
                    return None
            except (McpServerExited, McpTimeout):
                raise
            except McpError as err:
                raise _SketchRefused(str(err)) from err

    def _guarded_try(self) -> Optional[list]:
        """`_try_steps`, with the sketch taken back when it has a pattern and must be built again."""
        session = self.state.session
        if not any(step["command"].startswith("sketch.pattern.") for step in self.steps):
            return self._try_steps()
        session.checkpoint(LATE_GUARD)
        try:
            results = self._try_steps()
        except (McpServerExited, McpTimeout):
            raise
        except (McpError, StepFailed):
            session.restore(LATE_GUARD)
            raise
        (session.restore if results is None else session.forget)(LATE_GUARD)
        return results

    def _try_steps(self) -> Optional[list]:
        """Run the steps once. Returns None when an offset or a pattern made other curves than Fusion has."""
        results, wrong = batch_checked(self.state.session, self.steps, self.refusals.counts)
        if wrong is None:
            return results if self._patterns_fit() else None
        key, made = wrong
        self.refusals.reasons[key] = f"SolidCraft made {made} curves where Fusion recorded {self.refusals.counts[key]}"
        return None

    def _must_build_again(self, err: StepFailed) -> bool:
        """What follows a refused step: True for a new build, and False for the same steps without the refused constraint.
        Raises _SketchRefused when no retry can help."""
        step = self.steps[err.step] if 0 <= err.step < len(self.steps) else {"command": "?", "params": {}}
        if self._rename(step["command"], err) or self.refusals.build_again(step, self.made.out.optional, err):
            return True
        if self.refusals.drop(step, err):
            self.steps = self.refusals.applied(self.steps)
            return False
        if self.refusals.unjoin():
            return True
        raise _SketchRefused(f"step {step['command']}: {err.message}") from err

    def _patterns_fit(self) -> bool:
        """Learn the ids that show only in the built sketch, and refuse each pattern that did not put its copies where Fusion
        has them."""
        why = "SolidCraft puts the copies of the pattern in other places"
        try:
            find_waiting(self.state.session, self.name, self.made.ids, self.made.curves)
        except (McpServerExited, McpTimeout):
            raise
        except (McpError, LookupError, TypeError, ValueError) as err:
            log.warning("timeline item %d (%s): the built sketch cannot be read: %s", self.item.index, self.item.name, err)
            why = f"the converter cannot read the built sketch: {err}"
        wrong = [p for p in self.made.patterns.values() if p.reason is None and self.made.ids.pending & set(p.copies)]
        for pattern in wrong:
            self.refusals.reasons[pattern.key] = why
        return not wrong

    def _rename(self, command: str, err: StepFailed) -> bool:
        """SolidCraft already has a feature of this name, such as the sketch that it made for an extrude of a body
        face: take the next free name."""
        if command != "sketch.create" or "is called" not in err.message or self.renames >= MAX_SKETCH_RENAMES:
            return False
        self.state.sketch_names.add(self.name)
        self.renames += 1
        self.name = free_sketch_name(self.state, self.fusion_name)
        return True

    def _solved_dof(self, results: list):
        """The degrees of freedom of the sketch, after the constraints on the curves that show only in the built sketch."""
        late = map_late(self.made.mapper, self.item)
        self.built += late.losses
        if late.steps:
            return add_late(self.state.session, self.name, late.steps, self.refusals)
        solved = results[-1] if results and isinstance(results[-1], dict) else {}
        return solved.get("dof")

    def finish(self, results: list) -> List[Loss]:
        """Record the built sketch in the state and return its losses."""
        state, index, name = self.state, self.item.index, self.name
        dof = self._solved_dof(results)
        losses = self.built + self.refusals.of_built_sketch()
        state.sketches[index] = name
        state.sketch_names.add(name)
        problem = fit_texts(state.session, name, self.steps, results, self.made.drawer.inks)
        if problem:
            state.warnings.append(f"timeline item {index} ({self.fusion_name}): the text differs from the text in "
                                  f"Fusion: {problem}")
        feature_id = results[0].get("sketch") if results and isinstance(results[0], dict) else None
        if isinstance(feature_id, int) and not isinstance(feature_id, bool):
            state.sketch_refs[index] = (feature_id, link_ids(self.made.ids.curve_map(), self.steps, results))
        if name != self.fusion_name:
            state.warnings.append(f"timeline item {index} ({self.fusion_name}): the sketch is called {name} in "
                                  "SolidCraft, because SolidCraft or an earlier sketch already uses its name")
        if isinstance(dof, (int, float)) and dof > 0:
            losses.append(Loss(SKETCH_CONSTRAINT_DROPPED, index,
                               f"the sketch {name} has {dof:g} degrees of freedom left in SolidCraft",
                               "Add constraints or dimensions in SolidCraft if the sketch must be fully constrained."))
        return losses


def _sketch_failed(state, item, losses: List[Loss], name: str, why: str) -> List[Loss]:
    state.sketches[item.index] = None
    state.sketch_refs.pop(item.index, None)
    losses.append(Loss(FEATURE_NOT_SUPPORTED, item.index, f"the sketch {name} could not be built: {why}",
                       "The features that use this sketch fall back."))
    return losses
