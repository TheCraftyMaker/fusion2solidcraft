"""Shape parity for the final compare: two paired bodies agree when what only one of them has is below the tolerance.

Volume, area and bounding box only pair the bodies. SolidCraft cuts each body by the other inside a checkpoint,
measures what is left and restores the checkpoint, so neither input changes. SolidCraft has no query for the distance from a point to a
body, so the thickness of the left-over pieces stands in for it: a piece that is thicker than THIN_MM is a real
difference. A needle or fin with a volume under the limit passes.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .check import VOLUME_REL, count_differences, differences, geometry_partners
from .mcp_client import McpError, McpServerExited, McpTimeout
from .session import StepFailed

ABSOLUTE_MM3 = 1e-3
THIN_MM = 0.01
CHECKPOINT = "parity"
PASS, FAIL, UNDECIDED = "pass", "fail", "undecided"


class Undecided(Exception):
    """SolidCraft could not compute a difference."""


def volume_limit(fusion_volume: float) -> float:
    return max(VOLUME_REL * fusion_volume, ABSOLUTE_MM3)


def _thickness(body: dict) -> float:
    """The thickness of a piece: the smaller of its thinnest bounding box extent and 2 V / A, which is the thickness of a
    plate and is small for a thin piece that lies at an angle, where the bounding box is thick."""
    bbox = body["bbox"]
    low, high = (bbox["min"], bbox["max"]) if isinstance(bbox, dict) else (bbox[:3], bbox[3:])
    extent = min(float(h) - float(l) for l, h in zip(low, high))
    if len(low) != 3 or len(high) != 3:
        raise ValueError("a bounding box has 3 corner coordinates")
    area = body.get("area_mm2")
    return min(extent, 2 * body["volume_mm3"] / area) if isinstance(area, (int, float)) and area > 0 else extent


class ParityStopped(Exception):
    """The design may hold a half-cut body, so the final compare cannot go on."""


def _stopped(why: str) -> ParityStopped:
    return ParityStopped(f"the design may hold a half-cut body ({why})")


def only_in(session, target: str, tool: str) -> Tuple[float, float]:
    """The volume (mm3) and the largest thickness (mm) of what `target` has and `tool` does not.
    The cut runs on the live bodies inside a checkpoint, and the design goes back to its state before it.
    Raises Undecided when SolidCraft cannot say, and ParityStopped when the design cannot be put back."""
    try:
        session.checkpoint(CHECKPOINT)
    except McpServerExited:
        raise
    except McpTimeout as err:
        raise _stopped(f"no checkpoint: {err}") from err
    except McpError as err:
        raise Undecided(str(err)) from err
    failure: Optional[Exception] = None
    result = (0.0, 0.0)
    try:
        result = _measure_cut(session, target, tool)
    except McpTimeout as err:
        raise _stopped(f"the cut of {target} did not answer: {err}") from err
    except Undecided as err:
        failure = err
    finally:
        try:
            session.restore(CHECKPOINT)
        except McpServerExited:
            raise
        except Exception as err:
            raise _stopped(f"the checkpoint could not be restored: {err}") from err
    if failure is not None:
        raise failure
    return result


def _is_gone(session, reply: dict, target: str) -> bool:
    """Whether the cut removed the target. A body that several placements share is cut as an independent copy, which
    the reply names in `independent`, and that copy is the body that goes."""
    copies = {c.get("body"): c.get("copy") for c in reply.get("independent") or [] if isinstance(c, dict)}
    cut = copies.get(target, target)
    if cut in (reply.get("removed_bodies") or []):
        return True
    return cut == target and target not in session.body_names()


def _measure_cut(session, target: str, tool: str) -> Tuple[float, float]:
    step = {"command": "solid.combine",
            "params": {"target": target, "tools": [tool], "operation": "cut", "keep_tools": True}}
    try:
        reply = session.batch([step])[0]
        keys = ("changed_bodies", "created_bodies", "removed_bodies")
        if not isinstance(reply, dict) or not any(isinstance(reply.get(k), list) for k in keys):
            raise Undecided("SolidCraft did not say which bodies the cut changed")
        left = list(reply.get("changed_bodies") or []) + list(reply.get("created_bodies") or [])
        if not left and not _is_gone(session, reply, target):
            raise Undecided(f"the cut left no piece but {target} is not reported as removed")
        pieces = session.measure(left)["bodies"] if left else []
    except McpServerExited:
        raise
    except McpTimeout:
        raise
    except (StepFailed, McpError) as err:
        raise Undecided(str(err)) from err
    if any(not isinstance(b.get("volume_mm3"), (int, float)) for b in pieces):
        raise Undecided("the difference is not a closed body")
    try:
        thickness = max((_thickness(b) for b in pieces), default=0.0)
    except (KeyError, TypeError, ValueError, IndexError):
        raise Undecided("a piece of the difference has no valid bounding box") from None
    return sum(b["volume_mm3"] for b in pieces), thickness


def judge(session, ours: dict, theirs: dict) -> dict:
    """The parity of one pair, as a dict for `final_check.pairs`. `reasons` is set when the pair does not pass."""
    pair = {"body": ours["label"], "result": PASS, "only_in_solidcraft_mm3": None, "only_in_fusion_mm3": None,
            "max_deviation_mm": None, "max_thickness_mm": None, "notes": []}
    pair["notes"] = [f"{ours['label']}: {d}" for d in count_differences(ours, theirs)]
    try:
        mine, mine_thick = only_in(session, ours["key"], theirs["key"])
        yours, yours_thick = only_in(session, theirs["key"], ours["key"])
    except Undecided as err:
        pair["result"] = UNDECIDED
        pair["reasons"] = [f"{ours['label']}: SolidCraft could not compute the difference ({err})"]
        return pair
    thick = max(mine_thick, yours_thick)
    pair.update(only_in_solidcraft_mm3=mine, only_in_fusion_mm3=yours, max_thickness_mm=thick)
    limit = volume_limit(theirs["volume"])
    reasons = []
    if max(mine, yours) > limit:
        reasons.append(f"{ours['label']}: shape differs: {mine:.6g} mm3 only in SolidCraft, {yours:.6g} mm3 only in "
                       f"Fusion (limit {limit:.3g} mm3)")
    elif thick > THIN_MM:
        reasons.append(f"{ours['label']}: the difference is {thick:.3g} mm thick (limit {THIN_MM:g} mm)")
    if reasons:
        pair.update(result=FAIL, reasons=reasons)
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

