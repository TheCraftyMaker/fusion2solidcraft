"""The steps of one feature: what its mapper returns and the batch that runs them. A feature that fails at either
raises FeatureFailed with the loss to record."""

from __future__ import annotations

from typing import List, Optional

from .context import FeatureContext, NotMapped
from .mappers import mapper_for
from .mcp_client import McpError, McpServerExited, McpTimeout
from .picks import Unresolved
from .report import FEATURE_NOT_SUPPORTED, SELECTION_UNRESOLVED
from .session import StepFailed


class FeatureFailed(Exception):
    """A feature that did not convert, with the loss to record."""

    def __init__(self, code: str, message: str, suggestion: Optional[str] = None):  # pylint: disable=redefined-outer-name
        super().__init__(message)
        self.code, self.message, self.suggestion = code, message, suggestion


def mapped_steps(ctx: FeatureContext, item) -> List[dict]:
    mapper = mapper_for(item.type)
    if mapper is None:
        raise FeatureFailed(FEATURE_NOT_SUPPORTED, f"the timeline type {item.type} has no mapping")
    try:
        linked = ctx.feature.get("linked_from")
        if isinstance(linked, list):
            raise NotMapped(f"linked feature in {len(linked)} components")
        return mapper(ctx)
    except NotMapped as err:
        raise FeatureFailed(FEATURE_NOT_SUPPORTED, err.reason, err.suggestion) from err
    except Unresolved as err:
        raise FeatureFailed(SELECTION_UNRESOLVED, err.reason, "Pick the face, edge or body again in SolidCraft.") from err


def run_steps(session, steps: List[dict]) -> list:
    if not steps:
        return []
    try:
        return session.batch(steps)
    except StepFailed as err:
        raise FeatureFailed(FEATURE_NOT_SUPPORTED, f"SolidCraft refused step {err.step}: {err.message}",
                            suggestion(steps)) from err
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        raise FeatureFailed(FEATURE_NOT_SUPPORTED, f"SolidCraft refused the steps: {err}", suggestion(steps)) from err


def suggestion(steps) -> Optional[str]:
    """The SolidCraft commands that the mapper tried: the nearest commands to build the feature by hand."""
    commands = sorted({s["command"] for s in steps})
    return ", ".join(commands) if commands else None


def feature_ids(steps: list, results: list) -> List[int]:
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
