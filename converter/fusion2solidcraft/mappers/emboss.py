"""Emboss to solid.emboss.

The profiles are sketch regions (picks of kind `profile`) and the face is one picked body face, flat or curved. A
sketch text is a pick of another kind and has no mapping. The record has no emboss or deboss flag. The mode comes from
the result: the body of the face is larger after an emboss and smaller after a deboss. A horizontal distance, a vertical
distance or a rotation that is not zero has no mapping, because SolidCraft's offsets are not checked against them.
"""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped
from ..picks import resolve_face, resolve_profile

SUGGESTION = "solid.emboss"
EPS = 1e-12


def _mode(ctx: FeatureContext, face_pick: dict) -> str:
    token = face_pick.get("body_token")
    expected = next((b for b in ctx.result_bodies() if b["token"] == token), None)
    if expected is None or not ctx.bodies.has(token):
        raise NotMapped("the result of the emboss does not give the body of the face, so emboss or deboss is not known",
                        SUGGESTION)
    now = ctx.session.measure([ctx.bodies.sc_name(token)])["bodies"][0]["volume_mm3"]
    change = expected["volume_cm3"] * 1000.0 - now
    if abs(change) <= 1e-9 * max(abs(now), 1.0):
        raise NotMapped("the volume of the body does not change, so emboss or deboss is not known", SUGGESTION)
    return "emboss" if change > 0 else "deboss"


def map_emboss(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    if props.get("unreadable_picks") or props.get("read_errors"):
        raise NotMapped("Fusion did not give every pick or property of the emboss", SUGGESTION)
    for key in ("depth", "horizontal_distance", "vertical_distance", "rotation_angle"):
        if props.get(key) is None:
            raise NotMapped(f"Fusion did not give the {key} of the emboss", SUGGESTION)
    for key in ("horizontal_distance", "vertical_distance", "rotation_angle"):
        if abs(props[key]["value"]) > EPS:
            raise NotMapped(f"an emboss with {key} that is not zero has no mapping", SUGGESTION)
    picks = ctx.feature.get("picks", [])
    faces = [p for p in picks if p.get("kind") == "face"]
    profiles = [p for p in picks if p.get("kind") == "profile"]
    if len(faces) + len(profiles) != len(picks) or not profiles:
        raise NotMapped("the emboss has no sketch profile (a sketch text has no mapping)", SUGGESTION)
    if len(faces) != 1:
        raise NotMapped("an emboss on more than one face has no mapping", SUGGESTION)
    indexes = {p.get("sketch_index") for p in profiles}
    if len(indexes) != 1:
        raise NotMapped("the emboss uses profiles of more than one sketch", SUGGESTION)
    index = indexes.pop()
    sketch = ctx.sketches.get(index)
    if sketch is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", SUGGESTION)
    face = resolve_face(ctx, faces[0])
    depth = ctx.length("Depth", props["depth"])
    if props["depth"].get("value", 0.0) < 0:
        # SolidCraft takes only a positive depth. The mode, not the sign, tells emboss from deboss.
        depth = f"-({depth})"
    params = {
        "name": ctx.feature["name"],
        "sketch": sketch,
        "profiles": [resolve_profile(ctx, p) for p in profiles],
        "depth": depth,
        "face": face,
        "mode": _mode(ctx, faces[0]),
    }
    return [{"command": "solid.emboss", "params": params}]


def register(mappers: dict) -> None:
    mappers["Emboss"] = map_emboss
