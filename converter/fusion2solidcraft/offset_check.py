"""Runs the steps of a sketch that has sketch.offset steps, and takes the sketch back when SolidCraft offset another
number of curves than Fusion recorded."""

from __future__ import annotations

from typing import Dict, List, Optional

from .mcp_client import McpServerExited, McpTimeout
from .sketch_offsets import OffsetKey, offset_key

SKETCH_GUARD = "sketch-offset-guard"


def _made_curves(reply) -> Optional[int]:
    """The number of curves that a sketch.offset reply says it made, or None when the reply does not say."""
    if not isinstance(reply, dict):
        return None
    created = reply.get("created")
    curves = created.get("curves") if isinstance(created, dict) else reply.get("curves")
    if curves is None and isinstance(reply.get("sides"), list):
        curves = [c for side in reply["sides"] if isinstance(side, dict) for c in side.get("curves") or []]
    return len(curves) if isinstance(curves, list) else None


def batch_checked(session, steps: List[dict], counts: Dict[OffsetKey, int]):
    """Run the sketch steps. When an offset made another number of curves than Fusion recorded for it, SolidCraft has
    offset more or fewer curves than Fusion did, so the sketch is taken back and the key of that offset step is
    returned with the number made. The result is (results, None) otherwise. A sketch without an offset needs no checkpoint."""
    if not any(step["command"] == "sketch.offset" for step in steps):
        return session.batch(steps), None
    session.checkpoint(SKETCH_GUARD)
    try:
        results = session.batch(steps)
    except (McpServerExited, McpTimeout):
        raise
    except Exception:
        # A batch is all or nothing, but the restore makes sure that no part of a refused batch stays.
        session.restore(SKETCH_GUARD)
        raise
    for step, reply in zip(steps, results):
        if step["command"] != "sketch.offset":
            continue
        key, made = offset_key(step["params"]), _made_curves(reply)
        if made is not None and key in counts and made != counts[key]:
            session.restore(SKETCH_GUARD)
            return results, (key, made)
    session.forget(SKETCH_GUARD)
    return results, None
