"""Replays one sketch item in SolidCraft, and builds it again with what SolidCraft refused until it takes the steps."""

from __future__ import annotations

import copy
import logging
import math
from typing import Dict, List, Optional

from .context import FeatureContext
from .mcp_client import McpError, McpServerExited, McpTimeout
from .offset_check import batch_checked
from .picks import sketch_point_mm
from .report import FEATURE_NOT_SUPPORTED, SKETCH_CONSTRAINT_DROPPED, Loss
from .session import StepFailed
from .sketch_geometry import curve_ends, xy
from .sketch_offsets import OffsetKey, OffsetSteps, offset_key
from .sketches import sketch_build
from .topology import POINT_TOL_MM, edges_at
from .units import point_mm

log = logging.getLogger(__name__)
MAX_SKETCH_RENAMES = 50


def replay_sketch(state, item) -> List[Loss]:
    """Build the sketch item in SolidCraft and record it in `state`, the ConversionState. Returns the
    losses of the sketch. A sketch that does not build loses only itself: the features that use it fall back."""
    run = _SketchRun(state, item)
    while True:
        try:
            run.build()
        except Exception as err:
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
        self.name = self.sketch["name"] = _free_sketch_name(state, self.fusion_name)
        self.refused: Dict[OffsetKey, str] = {}  # each offset step that is drawn as recorded, and why
        self.counts: Dict[OffsetKey, int] = {}  # the number of curves that Fusion recorded for each offset step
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
        built, built_losses, ids = sketch_build(self.item.index, self.sketch, self.state.params, self._body,
                                                OffsetSteps(self.refused, self.counts))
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
                if self._rename(command, err) or self._refuse_offset(command, step, err):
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
        self.name = _free_sketch_name(self.state, self.fusion_name)
        return True

    def _refuse_offset(self, command: str, step: Optional[dict], err: StepFailed) -> bool:
        """SolidCraft cannot make this offset (its curves would cross): draw the curves as Fusion has them."""
        if command != "sketch.offset" or offset_key(step["params"]) in self.refused:
            return False
        self.refused[offset_key(step["params"])] = f"SolidCraft refused sketch.offset: {err.message}"
        return True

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
        feature_id = results[0].get("sketch") if results and isinstance(results[0], dict) else None
        if isinstance(feature_id, int) and not isinstance(feature_id, bool):
            state.sketch_refs[index] = (feature_id, dict(self.curve_ids))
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
        if isinstance(source, dict) and source.get("kind") == "edge" and not _source_resolves(ctx, source, curve,
                                                                                               sketch["transform"]):
            curve["projected_from"] = None
            curve["reference"] = True
    return sketch


def _free_sketch_name(state, base: str) -> str:
    """The sketch name itself when no sketch has it yet, else `base (2)`, `base (3)` and so on. The numbered names skip the
    names of every sketch in the bundle, so a sketch that comes later still gets its own name."""
    if base not in state.sketch_names:
        return base
    name, n = f"{base} (2)", 2
    while name in state.sketch_names or name in state.bundle_sketch_names:
        n += 1
        name = f"{base} ({n})"
    return name


def _sketch_failed(state, item, losses: List[Loss], name: str, why: str) -> List[Loss]:
    state.sketches[item.index] = None
    state.sketch_refs.pop(item.index, None)
    losses.append(Loss(FEATURE_NOT_SUPPORTED, item.index, f"the sketch {name} could not be built: {why}",
                       "The features that use this sketch fall back."))
    return losses


def _source_resolves(ctx: FeatureContext, source: dict, curve: dict, transform: List[float]) -> bool:
    """True when an edge of the source body lies at the source point and, for a curve with two ends, the edge seen in
    the sketch ends where the curve ends."""
    token = source.get("body")
    point = source.get("point")
    if not token or not ctx.bodies.has(token) or not isinstance(point, list) or len(point) != 3:
        return False
    edges = edges_at(ctx, ctx.bodies.sc_name(token), point_mm(point))
    ends = curve_ends(curve)
    if not ends:
        return bool(edges)
    want = [xy(e) for e in ends]  # the record's curves are in sketch space already
    for edge in edges:
        got = [sketch_point_mm(transform, [v / 10.0 for v in edge[k]]) for k in ("start", "end")]
        if any(all(math.dist(w, g) <= POINT_TOL_MM for w, g in zip(want, order)) for order in (got, got[::-1])):
            return True
    return False
