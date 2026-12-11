"""Occurrence to a SolidCraft component and its placement.

An Occurrence item writes no properties. The item name ends with the occurrence name (` Support:1`,
`CopyPaste Support:2`), and components.json gives the component and the transform of that occurrence. The first
Occurrence item of a component makes the component (component.create, which activates it, so the next sketches and
features go into it). Each later one is another placement of it (occurrence.copy), moved to its transform. A new
component stays at the origin until the next Occurrence item of the same component moves it, so the sketches and features
that build it run in its own frame, as Fusion's results are. A new component that must move and has no later item has no
mapping, because its features would be built in the world frame. Nested occurrences have no mapping.
"""

from __future__ import annotations

from typing import List, Optional

from ..context import FeatureContext, NotMapped
from ..units import cm_to_mm

SUGGESTION = "component.create, occurrence.copy, occurrence.move"
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def _occurrence_of(bundle, index: int) -> Optional[dict]:
    """The occurrence record of the Occurrence item: the one with the longest name that the item name ends with."""
    item_name = next(i.name for i in bundle.timeline if i.index == index).strip()
    matches = [o for o in bundle.components()["occurrences"]
               if item_name == o["name"] or item_name.endswith(" " + o["name"])]
    if not matches:
        return None
    longest = max(len(o["name"]) for o in matches)
    best = [o for o in matches if len(o["name"]) == longest]
    return best[0] if len(best) == 1 else None


def _matrix_mm(transform: List[float]) -> List[float]:
    out = list(transform)
    for i in (3, 7, 11):
        out[i] = cm_to_mm(out[i])
    return out


def _is_identity(matrix: List[float]) -> bool:
    return all(abs(a - b) <= 1e-9 for a, b in zip(matrix, IDENTITY))


def map_occurrence(ctx: FeatureContext) -> List[dict]:
    bundle = ctx.bundle
    occurrence = _occurrence_of(bundle, ctx.index)
    if occurrence is None:
        raise NotMapped("the item name does not match exactly one occurrence in components.json", SUGGESTION)
    if occurrence.get("parent"):
        raise NotMapped("a nested occurrence has no mapping", SUGGESTION)
    names = {c["id"]: c["name"] for c in bundle.components()["components"]}
    component = names.get(occurrence["component"])
    if component is None or len(occurrence.get("transform", [])) != 16:
        raise NotMapped("components.json has no component or no transform for the occurrence", SUGGESTION)
    same = [
        (item.index, other) for item in bundle.timeline if item.type == "Occurrence"
        for other in [_occurrence_of(bundle, item.index)] if other is not None and other["component"] == occurrence["component"]
    ]
    earlier = [o for i, o in same if i < ctx.index]
    later = any(i > ctx.index for i, _ in same)
    matrix = _matrix_mm(occurrence["transform"])
    placement = f"{component}:{len(earlier) + 1}"
    move = {"command": "occurrence.move", "params": {"occurrence": placement, "to_matrix": matrix}}
    if earlier:
        steps = []
        if len(earlier) == 1 and not _is_identity(_matrix_mm(earlier[0]["transform"])):
            # The new component stayed at the origin while its features were built, so it moves now.
            steps.append({"command": "occurrence.move", "params": {
                "occurrence": f"{component}:1", "to_matrix": _matrix_mm(earlier[0]["transform"])}})
        # A copy takes the transform of its source, so it always moves.
        return steps + [{"command": "occurrence.copy", "params": {"component": component}}, move]
    # Only top-level occurrences map, so the component goes under the root, not under the component that is active.
    steps = [{"command": "component.create", "params": {"name": component, "parent": 0, "grounded": False}}]
    if not _is_identity(matrix) and not later:
        raise NotMapped(f"the component {component} would move at once, and its features would be built in the world "
                        "frame, while Fusion's results are in the component frame", SUGGESTION)
    return steps


def moved_placement(bundle, index: int, component_name: str) -> Optional[List[float]]:
    """The transform (16 numbers, cm) of the first placement of the component, when it has moved before the timeline
    item `index`: its second Occurrence item ran and the transform is not the identity. Otherwise None."""
    ids = {c["id"] for c in bundle.components()["components"] if c["name"] == component_name}
    found = []
    for item in bundle.timeline:
        if item.type == "Occurrence" and item.index < index:
            occurrence = _occurrence_of(bundle, item.index)
            if occurrence is not None and occurrence["component"] in ids:
                found.append(occurrence)
    if len(found) < 2 or _is_identity(found[0]["transform"]):
        return None
    return found[0]["transform"]


def register(mappers: dict) -> None:
    mappers["Occurrence"] = map_occurrence
