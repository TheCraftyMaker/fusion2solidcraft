"""The profiles of an extrude, as one group for each call that SolidCraft needs.

One solid.extrude or surface.extrude takes the regions of one sketch, planar body faces, sketch texts or sketch curves.
A record with picks of several of these gives one group for each.
"""

from __future__ import annotations

from typing import Dict, List, NamedTuple

from ..context import FeatureContext, NotMapped
from ..picks import resolve_face
from ..profile_regions import sketch_regions
from ..sketch_text_box import is_text

SUGGESTION = "solid.extrude"
TARGET_ROLES = ("to", "to2", "from")


class Group(NamedTuple):
    """The profile fields of one step. `kind` is "faces", "regions", "text" or "curves"."""

    kind: str
    params: Dict[str, object]
    picks: List[dict]


def profile_picks(feature: dict) -> List[dict]:
    return [p for p in feature.get("picks", [])
            if p.get("kind") in ("profile", "face", "sketch_curve") and p.get("role") not in TARGET_ROLES]


def _curve(ctx: FeatureContext, pick: dict):
    return next((c for c in ctx.bundle.sketch(pick["sketch_index"])["curves"] if c["id"] == pick.get("curve_id")), None)


def _sketch_name(ctx: FeatureContext, index: int) -> str:
    name = ctx.sketches.get(index)
    if name is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", SUGGESTION)
    return name


def _drawn(ctx: FeatureContext, pick: dict, what: str) -> str:
    ref = ctx.sketch_ref(pick["sketch_index"], pick["curve_id"])
    if ref is None:
        raise NotMapped(f"SolidCraft did not draw the sketch {what} {pick['curve_id']}", SUGGESTION)
    return ref[1]


def _by_sketch(picks: List[dict]) -> List[List[dict]]:
    indices = list(dict.fromkeys(p.get("sketch_index") for p in picks))
    return [[p for p in picks if p.get("sketch_index") == i] for i in indices]


def _text_group(ctx: FeatureContext, picks: List[dict]) -> Group:
    """The letters of the texts of one sketch, as the text_regions of their links."""
    name = _sketch_name(ctx, picks[0]["sketch_index"])
    links = [_drawn(ctx, p, "text") for p in picks]
    return Group("text", {"sketch": name, "profiles": {"type": "text_regions", "links": links}}, picks)


def _curve_group(ctx: FeatureContext, picks: List[dict]) -> Group:
    name = _sketch_name(ctx, picks[0]["sketch_index"])
    return Group("curves", {"sketch": name, "curves": [_drawn(ctx, p, "curve") for p in picks]}, picks)


def _face_group(ctx: FeatureContext, picks: List[dict]) -> Group:
    return Group("faces", {"faces": [resolve_face(ctx, p) for p in picks]}, picks)


def profile_groups(ctx: FeatureContext, curves_allowed: bool) -> List[Group]:
    """The groups of the profile picks. Sketch curves that are no text are a profile only for a thin or surface extrude."""
    picks = profile_picks(ctx.feature)
    if not picks:
        raise NotMapped("the extrude records no profile", SUGGESTION)
    faces = [p for p in picks if p["kind"] == "face"]
    if faces and len(faces) != len(picks):
        raise NotMapped("the extrude mixes sketch profiles and body faces", SUGGESTION)
    if faces:
        return [_face_group(ctx, faces)]
    regions = [p for p in picks if p["kind"] == "profile"]
    texts, curves = [], []
    for pick in (p for p in picks if p["kind"] == "sketch_curve"):
        curve = _curve(ctx, pick)
        if curve is None:
            raise NotMapped(f"the extrude picks the sketch curve {pick.get('curve_id')}, which the sketch lacks", SUGGESTION)
        if not is_text(curve) and not curves_allowed:
            raise NotMapped(f"the extrude picks the sketch curve {pick['curve_id']}, which is not a text", SUGGESTION)
        (texts if is_text(curve) else curves).append(pick)
    groups = [Group("regions", sketch_regions(ctx, part, "extrude", SUGGESTION), part) for part in _by_sketch(regions)]
    groups += [_text_group(ctx, part) for part in _by_sketch(texts)]
    groups += [_curve_group(ctx, part) for part in _by_sketch(curves)]
    return groups
