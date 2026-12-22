"""The comparison of SolidCraft's cosmetic thread with Fusion's.

A cosmetic thread adds no shape of its own, so the shape check of the run cannot tell a right thread from a wrong one. The
steps run, each thread that SolidCraft made is read, and the steps are undone. The feature falls back unless the body,
internal or external, hand, pitch, major diameter and the two ends match Fusion's.
"""

from __future__ import annotations

from typing import List, Optional

from ..context import FeatureContext, NotMapped
from ..mcp_client import McpError, McpServerExited, McpTimeout
from ..session import StepFailed
from ..units import cm_to_mm
from ..vectors import dot, norm, sub, unit
from .thread_face import SAME_MM, SUGGESTION, point_mm

PROBE = "thread-readback"
# Fusion's major diameter is the middle of the class's limits and SolidCraft's is the basic size. Two sizes of one pitch
# differ by at least this part of the pitch.
MAJOR_PITCHES = 0.25


def _expected_span(props: dict, record: dict) -> List[float]:
    """Where Fusion's thread starts and ends, in mm from the low end of the face."""
    thread = props["thread"]
    height = norm(sub(point_mm(record["high_cm"]), point_mm(record["low_cm"])))
    if thread["is_full_length"]:
        return [0.0, height]
    offset = cm_to_mm((thread.get("offset") or {}).get("value", 0.0))
    far = min(height, offset + cm_to_mm(thread["length"]["value"]))
    return [offset, far] if props["location"] == "LowEnd" else [height - far, height - offset]


def _made_span(record: dict, made: dict) -> List[float]:
    low = point_mm(record["low_cm"])
    axis = unit(sub(point_mm(record["high_cm"]), low))
    ends = [[p + a * made[key] for p, a in zip(made["axis_point"], made["axis"])] for key in ("start", "end")]
    return sorted(dot(sub(end, low), axis) for end in ends)


def _difference(props: dict, record: dict, body: str, made: dict) -> Optional[str]:
    """What differs between the thread that SolidCraft made on a face and Fusion's thread, or None."""
    thread = props["thread"]
    if thread.get("pitch_cm") is None or thread.get("major_diameter_cm") is None or thread.get("is_internal") is None:
        return "Fusion did not give the pitch, the major diameter or the side of the thread"
    pitch, major = cm_to_mm(thread["pitch_cm"]), cm_to_mm(thread["major_diameter_cm"])
    hand = "left" if thread.get("is_right_handed") is False else "right"
    want, got = _expected_span(props, record), _made_span(record, made)
    checks = [
        (made["body"] == body, f"SolidCraft's thread is on the body {made['body']}, not {body}"),
        (made["internal"] == thread["is_internal"], "SolidCraft and Fusion differ in internal or external"),
        (made["hand"] == hand, f"SolidCraft's thread is {made['hand']} hand and Fusion's is {hand}"),
        (abs(made["pitch"] - pitch) <= 1e-6, f"SolidCraft's thread has a pitch of {made['pitch']:g} mm, Fusion's {pitch:g}"),
        (abs(made["major_diameter"] - major) <= MAJOR_PITCHES * pitch,
         f"SolidCraft's thread has a major diameter of {made['major_diameter']:g} mm, Fusion's {major:g}"),
        (max(abs(a - b) for a, b in zip(want, got)) <= SAME_MM,
         f"SolidCraft's thread runs from {round(got[0], 3):g} to {round(got[1], 3):g} mm along the face, "
         f"Fusion's from {round(want[0], 3):g} to {round(want[1], 3):g}"),
    ]
    return next((message for ok, message in checks if not ok), None)


def _read_back(ctx: FeatureContext, steps: List[dict]) -> Optional[list]:
    """The threads of each step, from a run of the steps that is undone. None when SolidCraft refuses a step: the run of
    the steps then reports the refusal. Any other error leaves the thread unchecked, so the feature falls back."""
    session = ctx.session
    session.checkpoint(PROBE)
    try:
        results = session.batch(steps)
    except (McpServerExited, McpTimeout):
        raise
    except StepFailed:
        results = None
    except McpError as err:
        session.restore(PROBE)
        raise NotMapped(f"SolidCraft could not read the thread back: {err}", SUGGESTION) from err
    session.restore(PROBE)
    if results is None:
        return None
    return [result.get("threads") or [result.get("thread")]
            for step, result in zip(steps, results) if step["command"] == SUGGESTION]


def verify(ctx: FeatureContext, props: dict, faces: list, steps: List[dict]) -> None:
    replies = _read_back(ctx, steps)
    if replies is None:
        return
    made = [thread for threads in replies for thread in threads if thread]
    if len(made) != len(faces):
        raise NotMapped(f"SolidCraft made {len(made)} threads for {len(faces)} faces", SUGGESTION)
    for (record, ref), thread in zip(faces, made):
        difference = _difference(props, record, ref["body"], thread)
        if difference:
            raise NotMapped(difference, SUGGESTION)
