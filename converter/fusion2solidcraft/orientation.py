"""Chooses between several forms of a step by the shape of Fusion's result."""

from __future__ import annotations

from itertools import chain
from typing import Callable, Iterable, List, Optional

from .context import FeatureContext, NotMapped, sc_component
from .mcp_client import McpError, McpServerExited, McpTimeout
from .session import StepFailed
from .shape import TOLERANCE_MM, Undecided, deviation

PROBE = "orientation"

# The bodies of a probed step that must have Fusion's shape, from the results of its batch.
Touched = Callable[[list], List[str]]


def _gives_fusions_shape(ctx: FeatureContext, steps: List[dict], data: bytes, component,
                         touched: Optional[Touched] = None) -> Optional[bool]:
    """Runs the steps, compares their bodies with Fusion's result and undoes all of it. The bodies are those that
    `touched` names, else the body in the params of the first step. None when SolidCraft refuses a step. A stopped or hung
    server is not asked to restore."""
    session = ctx.session
    session.checkpoint(PROBE)
    try:
        results = session.batch(steps)
        created = session.insert_step(data, sc_component(session, component))
        names = touched(results) if touched else [steps[0]["params"]["body"]]
        matches = bool(names) and all(
            any(deviation(session, name, other).max_mm <= TOLERANCE_MM for other in created) for name in names)
    except (McpServerExited, McpTimeout):
        raise
    except StepFailed:
        matches = None
    except (McpError, Undecided):
        matches = False
    session.restore(PROBE)
    return matches


def first_of_fusions_shape(ctx: FeatureContext, trials: List[dict], mismatch: str,
                           touched: Optional[Touched] = None) -> dict:
    """first_steps_of_fusions_shape for trials of one step each. Returns the step."""
    return first_steps_of_fusions_shape(ctx, [[step] for step in trials], mismatch, touched)[0]


def first_steps_of_fusions_shape(ctx: FeatureContext, trials: Iterable[List[dict]], mismatch: str,
                                 touched: Optional[Touched] = None) -> List[dict]:
    """The first of the trials whose bodies have the shape of Fusion's result. A trial is a list of steps, and `trials`
    gives the next one only when it is needed. When SolidCraft refuses every trial, the first one is kept, so that the
    conversion reports what SolidCraft says. When none has the shape, NotMapped with the message `mismatch`."""
    trials = iter(trials)
    first = next(trials)
    data = ctx.bundle.result_step(ctx.index)
    expected = ctx.bundle.result(ctx.index)
    if data is None or not expected or not expected.get("bodies"):
        raise NotMapped("the bundle has no Fusion result to choose between the forms of the feature", first[0]["command"])
    component = expected["bodies"][0].get("component")
    refused = True
    for trial in chain([first], trials):
        matches = _gives_fusions_shape(ctx, trial, data, component, touched)
        if matches:
            ctx.shape_proven = True
            return trial
        refused = refused and matches is None
    if refused:
        return first
    raise NotMapped(mismatch, first[0]["command"])


def oriented(ctx: FeatureContext, step: dict, swapped: dict, body: Optional[str] = None) -> dict:
    """The one of the two steps whose body has the shape of Fusion's result. SolidCraft and Fusion can put the two sides
    of a feature the other way round, which leaves the volume, the area and the counts as they were.

    `body` is the body that the step changes or makes, when its params have no `body`."""
    return first_of_fusions_shape(ctx, [step, dict(step, params=swapped)],
                                  "neither orientation of the feature gives the shape of Fusion's result",
                                  (lambda results: [body]) if body else None)
