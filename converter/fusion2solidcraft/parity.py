"""The final compare of the design with export.step, and its shape parity: two paired bodies agree when their surfaces
deviate by at most TOLERANCE_MM.

Volume, area and bounding box only pair the bodies. `inspect.compare` then measures the surface deviation of each
pair, both ways. It changes no body, so neither input changes. The bodies of export.step are imported between two
checkpoints, so the design is back as it was after the compare.
"""

from __future__ import annotations

import logging
from collections import Counter
from typing import Dict, List

from .check import count_differences, differences, geometry_partners, sc_body
from .mappers.derive import step_body_names
from .mcp_client import McpError, McpServerExited, McpTimeout
from .shape import TOLERANCE_MM, Undecided, deviation

log = logging.getLogger(__name__)
PASS, FAIL, UNDECIDED = "pass", "fail", "undecided"


class ParityStopped(Exception):
    """The design may hold the bodies of export.step, so the final compare cannot go on."""


# The errors that stop the conversion: no SolidCraft server is left, or the design may hold the bodies of export.step.
FATAL_ERRORS = (McpServerExited, McpTimeout, ParityStopped)


def judge(session, ours: dict, theirs: dict) -> dict:
    """The parity of one pair, as a dict for `final_check.pairs`. `reasons` is set when the pair does not pass."""
    pair = {"body": ours["label"], "result": PASS, "max_deviation_mm": None, "notes": []}
    pair["notes"] = [f"{ours['label']}: {d}" for d in count_differences(ours, theirs)]
    try:
        found = deviation(session, ours["key"], theirs["key"])
    except Undecided as err:
        pair["result"] = UNDECIDED
        pair["reasons"] = [f"{ours['label']}: SolidCraft could not compute the difference ({err})"]
        return pair
    pair["max_deviation_mm"] = found.max_mm
    if found.max_mm > TOLERANCE_MM:
        pair.update(result=FAIL, reasons=[f"{ours['label']}: shape differs: the surfaces deviate by up to "
                                          f"{found.max_mm:.4g} mm (limit {TOLERANCE_MM:g} mm)"])
    return pair


def final_check(session, ours: List[dict], theirs: List[dict]) -> dict:
    """Pair the bodies of `ours` with the bodies of `theirs` (same count, normalized as in check.sc_body) by geometry,
    then judge the shape of each pair. The face and edge counts only add notes."""
    free = list(ours)
    pairs: List[dict] = []
    reasons: List[str] = []
    for e in theirs:
        candidates = geometry_partners(free, e)
        if not candidates:
            nearest = min(free, key=lambda m: abs(m["volume"] - e["volume"]) / max(abs(e["volume"]), 1e-9))
            reasons.append(f"{e['label']}: no partner; nearest {nearest['label']}: "
                           + "; ".join(differences(nearest, e, counts=False)))
            continue
        tried = []
        for m in candidates:
            tried.append((m, judge(session, m, e)))
            if tried[-1][1]["result"] == PASS:
                break
        chosen = tried[-1] if tried[-1][1]["result"] == PASS else next(
            (t for t in tried if t[1]["result"] == UNDECIDED), tried[0])
        free.remove(chosen[0])
        pair = chosen[1]
        reasons += pair.pop("reasons", [])
        pairs.append(pair)
    out: Dict[str, object] = {"ok": not reasons, "reasons": reasons}
    if pairs:
        out["pairs"] = pairs
    notes = [n for p in pairs for n in p["notes"]]
    if notes:
        out["notes"] = notes
    return out


def hidden_names(bundle, bodies, session) -> List[str]:
    """The SolidCraft bodies that stand for a body that Fusion hides. `bodies` is the BodyMap of the conversion."""
    present = set(session.body_names())
    tokens = bundle.hidden_body_tokens()
    return sorted({n for t in tokens if bodies.has(t) for n in bodies.sc_names(t)} & present)


def hide_in_design(session, names: List[str], check: dict) -> None:
    """Hide the bodies in SolidCraft, as in Fusion, and name them in the notes of the final check."""
    notes = check.setdefault("notes", [])
    notes.append("hidden in Fusion, not in export.step: " + ", ".join(names))
    try:
        session.hide_bodies(names)
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        notes.append(f"SolidCraft could not hide these bodies: {', '.join(names)} ({err})")


def compare_in_checkpoint(bundle, session, hidden) -> dict:
    """Compare the bodies of the design, without the bodies in `hidden`, with the bodies of export.step, and take the
    import back. Raises ParityStopped when the checkpoint cannot be restored."""
    current = [b for b in session.measure()["bodies"] if b["name"] not in hidden]
    session.checkpoint("final-compare")
    try:
        outcome = _compare_with_export(bundle, session, current)
    except BaseException as first:
        try:
            session.restore("final-compare")
        except Exception as err:
            # The first error is raised, so the restore error and its traceback go to the log.
            log.exception("The checkpoint could not be restored after an error in the final compare")
            if isinstance(first, FATAL_ERRORS) or not isinstance(first, Exception):
                raise first from err  # the first error says more than a failed restore after it
            raise ParityStopped(f"the design may hold the bodies of export.step: {first}; "
                                f"the checkpoint could not be restored: {err}") from first
        raise
    try:
        session.restore("final-compare")
    except FATAL_ERRORS:
        raise
    except McpError as err:
        raise ParityStopped(f"the design may hold the bodies of export.step: the checkpoint could not be restored: {err}") from err
    return outcome


def _count_reason(current: List[dict], data: bytes, imported: int) -> str:
    """The body count difference, with the names that only one side has when export.step names its bodies."""
    reason = f"body count {len(current)} in SolidCraft, {imported} in export.step"
    step_names = step_body_names(data)
    if len(step_names) != imported:
        return reason
    ours = Counter(b["name"] for b in current)
    theirs = Counter(step_names)
    for side, names in (("SolidCraft", ours - theirs), ("export.step", theirs - ours)):
        if names:
            reason += f"; only in {side}: " + ", ".join(sorted(names.elements()))
    return reason


def _compare_with_export(bundle, session, current: List[dict]) -> dict:
    data = bundle.export_step()
    taken = set(session.body_names())
    try:
        created = session.insert_step(data)
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        return {"ok": False, "reasons": [f"export.step could not be imported: {err}"]}
    if taken & set(created):
        return {"ok": False, "reasons": [f"export.step bodies took names already in use: "
                                         f"{', '.join(sorted(taken & set(created)))}"]}
    if len(created) != len(current):
        return {"ok": False, "reasons": [_count_reason(current, data, len(created))]}
    solids = step_body_names(data)
    if len(created) < len(solids):
        return {"ok": False, "reasons": [f"SolidCraft imported {len(created)} of the {len(solids)} bodies in export.step "
                                         f"({', '.join(solids)}), so not every body is compared"]}
    imported = session.measure(created)["bodies"]
    return final_check(session, [sc_body(b) for b in current], [sc_body(b) for b in imported])
