"""Chooses between the two orientations of a step by the shape of Fusion's result."""

from __future__ import annotations

from typing import Optional

from .context import FeatureContext, NotMapped, sc_component
from .mcp_client import McpError, McpServerExited, McpTimeout
from .session import StepFailed
from .shape import TOLERANCE_MM, Undecided, deviation

PROBE = "orientation"


def _gives_fusions_shape(ctx: FeatureContext, step: dict, data: bytes, component, body: str) -> Optional[bool]:
    """Runs the step, compares the body of the step with Fusion's result and undoes all of it. None when SolidCraft refuses
    the step. A stopped or hung server is not asked to restore."""
    session = ctx.session
    session.checkpoint(PROBE)
    try:
        session.batch([step])
        created = session.insert_step(data, sc_component(session, component))
        matches = any(deviation(session, body, name).max_mm <= TOLERANCE_MM for name in created)
    except (McpServerExited, McpTimeout):
        raise
    except StepFailed:
        matches = None
    except (McpError, Undecided):
        matches = False
    session.restore(PROBE)
    return matches


def oriented(ctx: FeatureContext, step: dict, swapped: dict, body: Optional[str] = None) -> dict:
    """The one of the two steps whose body has the shape of Fusion's result. SolidCraft and Fusion can put the two sides
    of a feature the other way round, which leaves the volume, the area and the counts as they were. A step that
    SolidCraft refuses both ways is kept, so that the conversion reports what SolidCraft says.

    `body` is the body that the step changes or makes, when its params have no `body`."""
    data = ctx.bundle.result_step(ctx.index)
    expected = ctx.bundle.result(ctx.index)
    if data is None or not expected or not expected.get("bodies"):
        raise NotMapped("the bundle has no Fusion result to decide the orientation of the feature", step["command"])
    component = expected["bodies"][0].get("component")
    refused = True
    for params in (step["params"], swapped):
        trial = dict(step, params=params)
        matches = _gives_fusions_shape(ctx, trial, data, component, body or params["body"])
        if matches:
            ctx.shape_proven = True
            return trial
        refused = refused and matches is None
    if refused:
        return step
    raise NotMapped("neither orientation of the feature gives the shape of Fusion's result", step["command"])
