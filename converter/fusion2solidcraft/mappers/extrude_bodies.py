"""The bodies of each step of an extrude: the targets of a join, cut or intersect, or the names of the new bodies."""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional

from ..context import FeatureContext, NotMapped
from ..picks import resolve_body
from ..sketch_text_box import is_text
from .extrude_profiles import SUGGESTION, Group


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


def _new_bodies(ctx: FeatureContext) -> List[dict]:
    return sorted((b for b in ctx.result_bodies() if not ctx.bodies.has(b["token"])), key=_along_text(ctx) or (lambda b: 0.0))


def _names(ctx: FeatureContext, bodies: List[dict]) -> Dict[str, object]:
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in bodies]
    if len(names) == 1:
        return {"body_name": names[0]}
    return {"body_names": names} if names else {}


def step_bodies(ctx: FeatureContext, op: str) -> Dict[str, object]:
    """The bodies that a join, cut or intersect changes, or the names of the bodies that a new-body extrude makes."""
    if op == "new":
        return _names(ctx, _new_bodies(ctx))
    targets = [resolve_body(ctx, p) for p in ctx.feature.get("picks", [])
               if p.get("kind") == "body" and p.get("role") == "participant"]
    return {"targets": targets} if targets else {"all_bodies_touched": True}


def _lies_over(ctx: FeatureContext, group: Group, body: dict) -> bool:
    """True when a profile of the group lies under the box of the body, seen along the sketch normal."""
    for pick in group.picks:
        transform = ctx.bundle.sketch(pick["sketch_index"])["transform"]
        normal = [transform[2], transform[6], transform[10]]
        point, box = pick.get("point_cm") or pick["point"], body["bbox_cm"]
        if all(abs(normal[a]) > 0.999 or box[a] - 1e-6 <= point[a] <= box[a + 3] + 1e-6 for a in range(3)):
            return True
    return False


def _bodies_of_groups(ctx: FeatureContext, groups: List[Group]) -> List[Dict[str, object]]:
    """The body names of each new-body step: each result body goes to the one group whose profiles it lies over."""
    owned: List[List[dict]] = [[] for _ in groups]
    for body in _new_bodies(ctx):
        owners = [n for n, group in enumerate(groups) if _lies_over(ctx, group, body)]
        if len(owners) != 1:
            raise NotMapped(f"the new body {body['name']} does not lie over the profiles of one sketch",
                            "one solid.extrude per sketch")
        owned[owners[0]].append(body)
    return [_names(ctx, bodies) for bodies in owned]


def group_bodies(ctx: FeatureContext, op: str, groups: List[Group]) -> List[Dict[str, object]]:
    if len(groups) == 1:
        return [step_bodies(ctx, op)]
    if op == "intersect":
        raise NotMapped("one solid.extrude cannot take these profiles, and two would intersect twice", SUGGESTION)
    if op != "new":
        return [step_bodies(ctx, op)] * len(groups)
    if any(g.kind == "text" for g in groups):
        raise NotMapped("one solid.extrude cannot take a sketch text with other profiles, and the new bodies of two "
                        "cannot be named", SUGGESTION)
    return _bodies_of_groups(ctx, groups)
