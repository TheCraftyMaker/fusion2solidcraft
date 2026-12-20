"""Extrude to solid.extrude.

The record is the add-in's Extrude record, pinned by `extrude_properties` in schema/features/extrude.schema.json. The profiles
are the picks of kind `profile` (a sketch region) or `face` (a planar body face). The body picks with the role
`participant` are the targets of a join, cut or intersect. With none, every body the extrude touches takes part, as
in Fusion (all_bodies_touched). A property that is null, because Fusion did not give it, makes the feature fall
back. Distances come from the model parameters with the roles `AlongDistance` and `AgainstDistance` when the bundle
has them. A record with read_errors or unreadable_picks makes the feature fall back, as for the body operations,
because a failed read of the participants must not become all_bodies_touched.
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional

from ..context import FeatureContext, NotMapped, ensure_complete, ensure_named
from ..picks import resolve_body, resolve_face, resolve_profile
from ..sketch_text import is_text
from .extrude_split import split_join

SUGGESTION = "solid.extrude"

OPERATIONS = {"NewBody": "new", "Join": "join", "Cut": "cut", "Intersect": "intersect"}
STARTS = ("ProfilePlaneStartDefinition", "OffsetStartDefinition")


def _required(props: dict, key: str, what: str):
    value = props.get(key)
    if value is None:
        raise NotMapped(f"Fusion did not give the {what} of the extrude", SUGGESTION)
    return value


def _side(ctx: FeatureContext, extent: dict, role: str, second: bool, one_side: bool = False) -> Dict[str, object]:
    kind = extent.get("type")
    if kind == "DistanceExtentDefinition":
        return {"distance2" if second else "distance": ctx.length(role, extent.get("distance"))}
    if kind == "AllExtentDefinition":
        direction = extent.get("direction")
        if direction != "Positive" and not (one_side and direction == "Negative"):
            raise NotMapped(f"a through-all extent with the direction {direction} has no mapping",
                            "solid.extrude with through_all")
        side: Dict[str, object] = {"through_all2" if second else "through_all": True}
        if direction == "Negative":
            side["direction"] = "negative"
        return side
    raise NotMapped(f"the extent {kind} has no mapping", "solid.extrude with a distance or through_all")


def _no_taper(props: dict, key: str) -> None:
    taper = props.get(key)
    if taper is None or taper.get("value") is None:
        raise NotMapped("Fusion did not give the taper angle of the extrude", "solid.extrude with taper")
    if abs(taper["value"]) > 1e-12:
        raise NotMapped("a taper angle has no mapping yet", "solid.extrude with taper")


def _text_profiles(ctx: FeatureContext, picks: List[dict]) -> Dict[str, object]:
    """The letters of the sketch texts that the picks name, as the text_regions of their links."""
    if not all(p["kind"] == "sketch_curve" for p in picks):
        raise NotMapped("the extrude mixes a sketch text with other profiles", SUGGESTION)
    sketches = {p.get("sketch_index") for p in picks}
    if len(sketches) != 1:
        raise NotMapped("the extrude uses texts of more than one sketch", "one solid.extrude per sketch")
    index = sketches.pop()
    name = ctx.sketches.get(index)
    if name is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", SUGGESTION)
    curves = {c["id"]: c for c in ctx.bundle.sketch(index)["curves"]}
    links = []
    for p in picks:
        curve = curves.get(p.get("curve_id"))
        if curve is None or not is_text(curve):
            raise NotMapped(f"the extrude picks the sketch curve {p.get('curve_id')}, which is not a text", SUGGESTION)
        ref = ctx.sketch_ref(index, p["curve_id"])
        if ref is None:
            raise NotMapped(f"SolidCraft did not draw the sketch text {p['curve_id']}", SUGGESTION)
        links.append(ref[1])
    return {"sketch": name, "profiles": {"type": "text_regions", "links": links}}


def _profiles(ctx: FeatureContext) -> Dict[str, object]:
    picks = [p for p in ctx.feature.get("picks", []) if p.get("kind") in ("profile", "face", "sketch_curve")]
    if not picks:
        raise NotMapped("the extrude records no profile", SUGGESTION)
    if any(p["kind"] == "sketch_curve" for p in picks):
        return _text_profiles(ctx, picks)
    if any(p["kind"] == "face" for p in picks):
        if not all(p["kind"] == "face" for p in picks):
            raise NotMapped("the extrude mixes sketch profiles and body faces", SUGGESTION)
        return {"faces": [resolve_face(ctx, p) for p in picks]}
    sketches = {p.get("sketch_index") for p in picks}
    if len(sketches) != 1:
        raise NotMapped("the extrude uses profiles of more than one sketch", "one solid.extrude per sketch")
    index = sketches.pop()
    name = ctx.sketches.get(index)
    if name is None:
        raise NotMapped(f"its sketch (timeline index {index}) was not built in SolidCraft", SUGGESTION)
    return {"sketch": name, "profiles": [resolve_profile(ctx, p) for p in picks], "exact_regions": True}


def _operation(props: dict) -> str:
    """The SolidCraft operation of the extrude. A thin or surface extrude has no mapping."""
    operation = _required(props, "operation", "operation")
    ensure_named("operation", operation, SUGGESTION)
    op = OPERATIONS.get(operation)
    if op is None:
        raise NotMapped(f"the operation {operation} has no mapping", "solid.extrude with operation new_component")
    if _required(props, "is_thin_extrude", "thin flag"):
        raise NotMapped("a thin extrude has no mapping yet", "solid.extrude with thin: true")
    if not _required(props, "is_solid", "solid flag"):
        raise NotMapped("a surface extrude has no mapping yet", "surface.extrude")
    return op


def _extents(ctx: FeatureContext, props: dict, extent_type: str, one: dict) -> Dict[str, object]:
    if extent_type == "OneSide":
        return _side(ctx, one, "AlongDistance", False, one_side=True)
    if extent_type == "TwoSides":
        _no_taper(props, "taper_angle_two")
        params = _side(ctx, one, "AlongDistance", False)
        params.update(_side(ctx, _required(props, "extent_two", "second extent"), "AgainstDistance", True))
        return params
    if extent_type == "Symmetric":
        params = _side(ctx, one, "AlongDistance", False)
        if not isinstance(one.get("isFullLength"), bool):
            raise NotMapped("the symmetric extent has no isFullLength, so its distance may be whole or half",
                            "solid.extrude with direction symmetric")
        params["direction"] = "symmetric"
        params["convention"] = "total_distance" if one["isFullLength"] else "legacy_per_side"
        return params
    raise NotMapped(f"the extent type {extent_type} has no mapping", SUGGESTION)


def _along_text(ctx: FeatureContext) -> Optional[Callable[[dict], float]]:
    """For an extrude of sketch text: the place of a result body along the text, in world cm. SolidCraft makes the letters
    in the order of the text and Fusion names them in another order, so the names follow this place."""
    pick = next((p for p in ctx.feature.get("picks", []) if p.get("kind") == "sketch_curve"), None)
    if pick is None:
        return None
    sketch = ctx.bundle.sketch(pick["sketch_index"])
    curve = next((c for c in sketch["curves"] if c["id"] == pick["curve_id"] and is_text(c)), None)
    if curve is None:
        return None
    angle, t = curve["geometry"]["angle"], sketch["transform"]
    direction = [math.cos(angle) * t[r] + math.sin(angle) * t[r + 1] for r in (0, 4, 8)]

    def place(body: dict) -> float:
        box = body["bbox_cm"]
        return sum(direction[a] * (box[a] + box[a + 3]) / 2 for a in range(3))
    return place


def _bodies(ctx: FeatureContext, op: str) -> Dict[str, object]:
    """The bodies that a join, cut or intersect changes, or the names of the bodies that a new-body extrude makes."""
    targets = [resolve_body(ctx, p) for p in ctx.feature.get("picks", [])
               if p.get("kind") == "body" and p.get("role") == "participant"]
    if op != "new":
        return {"targets": targets} if targets else {"all_bodies_touched": True}
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component"))
             for b in sorted(ctx.result_bodies(), key=_along_text(ctx) or (lambda b: 0.0)) if not ctx.bodies.has(b["token"])]
    if len(names) == 1:
        return {"body_name": names[0]}
    return {"body_names": names} if names else {}


def map_extrude(ctx: FeatureContext) -> List[dict]:
    props = ctx.feature.get("properties", {})
    ensure_complete(ctx, "extrude")
    op = _operation(props)
    extent_type = _required(props, "extent_type", "extent type")
    ensure_named("extent_type", extent_type, SUGGESTION)
    one = _required(props, "extent_one", "first extent")
    start = _required(props, "start_extent", "start").get("type")
    if start not in STARTS:
        raise NotMapped(f"the start {start} has no mapping", "solid.extrude with start_offset or from")
    _no_taper(props, "taper_angle_one")

    params: Dict[str, object] = {"name": ctx.feature["name"]}
    params.update(_profiles(ctx))
    params["operation"] = op
    params.update(_extents(ctx, props, extent_type, one))
    if start == "OffsetStartDefinition":
        params["start_offset"] = ctx.length(None, props["start_extent"].get("offset"))
    params.update(_bodies(ctx, op))
    return split_join(ctx, params, lambda: _bodies(ctx, "new"))


def register(mappers: dict) -> None:
    mappers["Extrude"] = map_extrude
