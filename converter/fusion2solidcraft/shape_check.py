"""The shape check of every feature that has a Fusion result. Each SolidCraft body is compared with Fusion's body from
results/<index>.step."""

from __future__ import annotations

from typing import Dict, List, Optional

from .check import CheckOutcome, check_result, count_differences, fusion_body, sc_body, size_differences
from .context import FeatureContext, sc_component
from .mcp_client import McpError, McpServerExited, McpTimeout
from .shape import TOLERANCE_MM, Undecided, deviation

SHAPE_CHECKPOINT = "shape"


def check_shape(ctx: FeatureContext, subset: List[dict], expected: dict, hints: Dict[str, str],
                counted: CheckOutcome) -> CheckOutcome:
    """The check again with the shape. A result on the wrong side, or with two values swapped, can have the counts, the
    volume, the area and the bounding box of Fusion's result, so every feature gets this check: the body count and the
    bounding boxes must agree, the volume and area must agree within the pairing limits, and each SolidCraft body must lie
    within TOLERANCE_MM of Fusion's body from results/<index>.step. The count, volume and area differences go into
    `notes`. Any other outcome is `counted` with the reasons that the shape compare adds. A SolidCraft error in the
    compare is one of those reasons."""
    geometry = check_result({"bodies": subset}, expected, hints, counts=False, pairing=True)
    data = ctx.bundle.result_step(ctx.index)
    if not geometry.ok or data is None:
        return counted
    bodies = expected["bodies"]
    session = ctx.session
    session.checkpoint(SHAPE_CHECKPOINT)
    try:
        reasons = _shape_reasons(session, data, bodies, geometry.pairs)
    except (McpServerExited, McpTimeout):
        raise  # the server cannot restore after it stopped or hung
    except McpError as err:
        session.restore(SHAPE_CHECKPOINT)
        return CheckOutcome(False, counted.reasons + [f"the shape compare with Fusion's bodies could not run: {err}"])
    except BaseException:
        session.restore(SHAPE_CHECKPOINT)
        raise
    session.restore(SHAPE_CHECKPOINT)
    if reasons is None:
        return counted
    if reasons:
        return CheckOutcome(False, counted.reasons + reasons)
    measured = {b["name"]: sc_body(b) for b in subset}
    notes = []
    for token, partner in geometry.pairs.items():
        theirs = fusion_body(next(b for b in bodies if b["token"] == token))
        notes += [f"{partner}: {note}" for note in count_differences(measured[partner], theirs)
                  + size_differences(measured[partner], theirs)]
    return CheckOutcome(True, [], geometry.pairs, notes)


def _shape_reasons(session, data: bytes, bodies: List[dict], pairs: Dict[str, str]) -> Optional[List[str]]:
    """Import Fusion's bodies from `data` and compare each SolidCraft partner with its Fusion body. Returns the shape
    differences, or None when the import did not give one new body for each Fusion body."""
    taken = set(session.body_names())
    created = session.insert_step(data, sc_component(session, bodies[0].get("component")))
    if len(created) != len(bodies) or taken & set(created):
        return None
    found = {b["token"]: name for b, name in zip(bodies, created)}
    reasons = []
    for token, partner in pairs.items():
        try:
            largest = deviation(session, partner, found[token]).max_mm
        except Undecided as err:
            reasons.append(f"{partner}: SolidCraft could not compare the shape with Fusion's body ({err})")
            continue
        if largest > TOLERANCE_MM:
            reasons.append(f"{partner}: shape differs from Fusion's body: the surfaces deviate by up to "
                           f"{largest:.4g} mm (limit {TOLERANCE_MM:g} mm)")
    return reasons
