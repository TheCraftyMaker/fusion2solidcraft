"""The Fusion component that a timeline item works in, and Fusion's result boxes moved into the world frame."""

from __future__ import annotations

from typing import Dict, Optional

from .context import sc_component, type_key
from .mappers.components import moved_placement


def _result_component(bundle, index: int) -> Optional[str]:
    result = bundle.result(index)
    bodies = result["bodies"] if result else []
    return bodies[0].get("component") if bodies else None


def sketch_components(bundle) -> Dict[int, str]:
    """The Fusion component of each sketch: the component of the first feature with a result that uses the sketch."""
    found: Dict[int, str] = {}
    for item in bundle.timeline:
        if type_key(item.type) == "Sketch":
            continue
        try:
            picks = bundle.feature(item.index).get("picks", [])
        except KeyError:
            continue
        component = _result_component(bundle, item.index)
        for pick in picks:
            if component and pick.get("kind") in ("profile", "sketch_curve") and pick.get("sketch_index") not in found:
                found[pick["sketch_index"]] = component
    return found


def target_component(state, index: int) -> Optional[str]:
    """The Fusion component that the timeline item works in, or None when the item does not say (it then runs where it
    is): a sketch works in the component of the feature that uses it, a feature in the component of its result body.
    `state` is the ConversionState."""
    item = next(i for i in state.bundle.timeline if i.index == index)
    kind = type_key(item.type)
    if kind in ("Occurrence", "ConstructionPlane", "Derive"):
        return None
    if kind == "Sketch":
        return state.sketch_components.get(index)
    return _result_component(state.bundle, index)


def enter_component(state, item) -> None:
    """Activate the component that the item belongs to (the root for a root feature), so that it does not run in the
    component that the last Occurrence left active."""
    component = target_component(state, item.index)
    if component is not None:
        state.session.activate(sc_component(state.session, component))


def expected_in_world(bundle, index: int, expected: dict) -> dict:
    """Fusion's result boxes are in the frame of the body's component. SolidCraft measures in the world, so the box of a
    body in a component that has moved goes through the placement of that component."""
    bodies = []
    for body in expected["bodies"]:
        matrix = moved_placement(bundle, index, body.get("component"))
        if matrix is not None:
            lo, hi = body["bbox_cm"][:3], body["bbox_cm"][3:]
            corners = [[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            moved = [[sum(matrix[4 * r + c] * p[c] for c in range(3)) + matrix[4 * r + 3] for r in range(3)] for p in corners]
            body = dict(body, bbox_cm=[min(m[a] for m in moved) for a in range(3)] + [max(m[a] for m in moved) for a in range(3)])
        bodies.append(body)
    return dict(expected, bodies=bodies)
