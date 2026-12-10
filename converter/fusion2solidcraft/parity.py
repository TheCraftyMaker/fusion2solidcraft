"""Shape parity for the final compare: two paired bodies agree when their surfaces deviate by at most TOLERANCE_MM.

Volume, area and bounding box only pair the bodies. `inspect.compare` then measures the surface deviation of each
pair, both ways. It changes no body, so neither input changes.
"""

from __future__ import annotations

from typing import Dict, List

from .check import count_differences, differences, geometry_partners
from .shape import TOLERANCE_MM, Undecided, deviation

PASS, FAIL, UNDECIDED = "pass", "fail", "undecided"


class ParityStopped(Exception):
    """The design may hold the bodies of export.step, so the final compare cannot go on."""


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

