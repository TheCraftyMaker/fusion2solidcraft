"""Thread to solid.thread, and the thread data that a thread and a tapped hole share.

The record is the add-in's Thread record, pinned by `thread_properties` in schema/features/thread.schema.json. The threaded
faces are picks with the role `face`, in the order of the faces of the record.

A full-length thread is one solid.thread on all its faces. A thread with a length gives one step for each face, because
SolidCraft takes one `from` point in a step: the point on the axis at the end that Fusion measures from.

A cosmetic thread gets its face diameter from thread_face and is compared with Fusion's in thread_check. A modeled
solid.thread sizes the face itself, and the shape check of the run judges it.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from ..context import FeatureContext, NotMapped, ensure_complete
from ..pick_base import _owner
from ..picks import resolve_face
from .thread_check import verify
from .thread_face import SUGGESTION, point_mm, resize

ENDS = {"LowEnd": "low_cm", "HighEnd": "high_cm"}
ZERO_CM = 1e-9
_BSP_COUNT = re.compile(r"^(G [\d /]+)-\d+$")


def thread_basics(ctx: FeatureContext, thread: Optional[dict], owner: str, suggestion: str) -> Dict[str, object]:
    """designation, and class, hand and modeled when they are not SolidCraft's default. `owner` names the feature that
    has the thread, for the messages."""
    if not thread or not thread.get("designation"):
        raise NotMapped(f"Fusion did not give the thread of {owner}", suggestion)
    if thread.get("is_modeled") is None or thread.get("is_full_length") is None:
        raise NotMapped(f"Fusion did not give the thread settings of {owner} (modeled and length)", suggestion)
    basics: Dict[str, object] = {"designation": thread["designation"].strip()}
    if thread.get("class"):
        basics["class"] = thread["class"]
    if thread.get("is_right_handed") is False:
        basics["hand"] = "left"
    if thread.get("is_modeled"):
        basics["modeled"] = True
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): SolidCraft cuts a modeled thread in its "
                            "own form, which can differ from Fusion's")
    return basics


def _faces(ctx: FeatureContext, props: dict) -> List[tuple]:
    """(record of the face, SolidCraft face reference) of each threaded face."""
    records = props.get("faces") or []
    picks = [p for p in ctx.feature.get("picks", []) if p.get("kind") == "face" and p.get("role") == "face"]
    if not records or len(records) != len(picks):
        raise NotMapped(f"the thread has {len(records)} faces and {len(picks)} face picks", SUGGESTION)
    return [(record, {"body": _owner(ctx, pick), "point": resolve_face(ctx, pick)}) for record, pick in zip(records, picks)]


def _limits(ctx: FeatureContext, props: dict) -> Dict[str, object]:
    """length and offset of a thread that is not full length, with the record key of the end they are measured from."""
    thread = props["thread"]
    end = ENDS.get(props.get("location"))
    if end is None:
        raise NotMapped("Fusion did not give the end that the length of the thread is measured from", SUGGESTION)
    params: Dict[str, object] = {"length": ctx.length(None, thread.get("length")), "end": end}
    offset = thread.get("offset")
    if offset and abs(offset["value"]) > ZERO_CM:
        params["offset"] = ctx.length(None, offset)
    return params


def _steps(ctx: FeatureContext, props: dict, faces: list, basics: dict) -> List[dict]:
    name = ctx.feature["name"]
    if props["thread"]["is_full_length"]:
        return [{"command": SUGGESTION, "params": {"name": name, "faces": [ref for _, ref in faces], **basics}}]
    limits = _limits(ctx, props)
    end = limits.pop("end")
    steps = []
    for n, (record, ref) in enumerate(faces):
        step = {"name": name if n == 0 else f"{name} ({n + 1})", "faces": [ref], **basics, **limits,
                "from": point_mm(record[end])}
        steps.append({"command": SUGGESTION, "params": step})
    return steps


def map_thread(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "thread")
    props = ctx.feature.get("properties", {})
    basics = thread_basics(ctx, props.get("thread"), "the thread feature", SUGGESTION)
    basics["designation"] = _BSP_COUNT.sub(r"\1", basics["designation"])
    faces = _faces(ctx, props)
    if basics.get("modeled"):
        return _steps(ctx, props, faces, basics)
    offsets = resize(ctx, props, faces)
    steps = offsets + _steps(ctx, props, faces, basics)
    verify(ctx, props, faces, steps)
    return steps


def register(mappers: dict) -> None:
    mappers["Thread"] = map_thread
