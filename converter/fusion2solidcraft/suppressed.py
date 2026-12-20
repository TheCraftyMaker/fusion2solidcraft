"""A feature or sketch that is suppressed in Fusion: build it in SolidCraft at its place in the timeline, then suppress it
with timeline.suppress, so that the user can turn it on later. Nothing is checked, because Fusion gives no result bodies
for a suppressed feature. What cannot be built this way keeps the old outcome: a fallback with the loss that the item
changes nothing."""

from __future__ import annotations

import logging
from typing import List, Tuple

from .context import type_key
from .feature_steps import FeatureFailed, mapped_steps, run_steps
from .mappers import mapper_for
from .mcp_client import McpError, McpServerExited, McpTimeout
from .session import StepFailed
from .report import FALLBACK, FEATURE_NOT_SUPPORTED, SKETCH, SUPPRESSED, Loss
from .sketch_run import replay_sketch

log = logging.getLogger(__name__)
NOT_BUILT = "the item is suppressed in Fusion, so it changes nothing"
IN_COMPONENT = "the design has components, and Fusion does not say which component a suppressed item belongs to"


def convert_suppressed(state, item) -> Tuple[str, List[Loss]]:
    """Returns the status and the losses of a suppressed timeline item."""
    if state.has_components:
        return _not_built(item, IN_COMPONENT)
    if type_key(item.type) == "Sketch":
        return _sketch(state, item)
    return _feature(state, item)


def _not_built(item, why: str) -> Tuple[str, List[Loss]]:
    return FALLBACK, [Loss(FEATURE_NOT_SUPPORTED, item.index, f"{NOT_BUILT}: {why}", None)]


def _sketch(state, item) -> Tuple[str, List[Loss]]:
    losses = replay_sketch(state, item)
    if state.sketches.get(item.index) is None:
        return SKETCH, losses
    ref = state.sketch_refs.get(item.index)
    if ref is None:
        losses.append(Loss(FEATURE_NOT_SUPPORTED, item.index, "SolidCraft gave no feature id for the sketch, so it is not "
                           "suppressed", "Suppress the sketch in SolidCraft."))
        return SKETCH, losses
    state.suppressed_sketches.append((item.name, ref[0]))
    return SUPPRESSED, losses


def suppress_sketches(state) -> None:
    """Suppress the sketches that are suppressed in Fusion, after the last item. A suppressed feature of the timeline may
    use one of them, and SolidCraft cannot build a feature on a suppressed sketch. A refusal goes to the warnings."""
    if not state.suppressed_sketches:
        return
    try:
        state.session.batch([_suppress_step([feature for _, feature in state.suppressed_sketches])])
    except (McpServerExited, McpTimeout):
        raise
    except (McpError, StepFailed) as err:
        names = ", ".join(name for name, _ in state.suppressed_sketches)
        state.warnings.append(f"SolidCraft refused to suppress the sketches {names}, which are suppressed in Fusion: {err}")


def _feature(state, item) -> Tuple[str, List[Loss]]:
    if mapper_for(item.type) is None:
        return _not_built(item, f"the timeline type {item.type} has no mapping")
    try:
        feature = state.bundle.feature(item.index)
    except KeyError:
        feature = {"index": item.index, "name": item.name, "type": item.type, "properties": {}, "picks": []}
    ctx = state.context(item.index, feature, suppressed=True)
    checkpoint = f"item-{item.index}"
    state.session.checkpoint(checkpoint)
    state.bodies.checkpoint(checkpoint)
    try:
        steps = mapped_steps(ctx, item)
        results = run_steps(state.session, steps)
        ids = _feature_ids(steps, results)
        if not ids:
            raise FeatureFailed(FEATURE_NOT_SUPPORTED, "SolidCraft gave no feature id for the new feature")
        run_steps(state.session, [_suppress_step(ids)])
    except FeatureFailed as failed:
        return _undo(state, item, checkpoint, failed.message)
    except (McpServerExited, McpTimeout):
        raise
    except Exception as err:
        log.exception("timeline item %d (%s): the converter failed on this suppressed feature", item.index, item.name)
        return _undo(state, item, checkpoint, f"the converter failed on this feature: {type(err).__name__}: {err}")
    state.session.forget(checkpoint)
    return SUPPRESSED, ctx.losses


def _undo(state, item, checkpoint: str, why: str) -> Tuple[str, List[Loss]]:
    """Go back to the design before the item: the half-built feature must not stay in the timeline."""
    state.session.restore(checkpoint)
    state.bodies.restore(checkpoint)
    return _not_built(item, why)


def _suppress_step(ids: List[int]) -> dict:
    return {"command": "timeline.suppress", "params": {"features": ids, "suppressed": True}}


def _feature_ids(steps: list, results: list) -> List[int]:
    """The feature ids that the steps made: `feature` of each result, and `sketch` of a sketch.create result."""
    ids: List[int] = []
    for step, result in zip(steps, results):
        if not isinstance(result, dict):
            continue
        for key in ("feature", "sketch" if step["command"] == "sketch.create" else "feature"):
            value = result.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value not in ids:
                ids.append(value)
    return ids
