"""Which imported SolidCraft bodies are which body of a Fusion result, when the order of the import does not say it.

The names in results/<index>.step are not Fusion's body names, so only the geometry can identify a body. A Fusion body
with more than one lump is one solid for each lump in the STEP file, and so one SolidCraft body for each lump.
"""

from __future__ import annotations

from collections import Counter
from typing import List

from .check import BBOX_MM, differences, fusion_body, geometry_partners, sc_body


def _inside(m: dict, e: dict) -> bool:
    low = all(m["bbox"][i] >= e["bbox"][i] - BBOX_MM for i in range(3))
    return low and all(m["bbox"][i] <= e["bbox"][i] + BBOX_MM for i in range(3, 6))


def _together(parts: List[dict]) -> dict:
    """The parts as one body."""
    box = [min(p["bbox"][i] for p in parts) for i in range(3)] + [max(p["bbox"][i] for p in parts) for i in range(3, 6)]
    return dict(parts[0], volume=sum(p["volume"] for p in parts), area=sum(p["area"] for p in parts), bbox=box)


def _error(m: dict, e: dict) -> float:
    return sum(abs(m[k] - e[k]) / max(abs(e[k]), 1e-9) for k in ("volume", "area"))


def _lumps(i: int, free: List[dict], e: dict, partners: List[List[dict]]) -> List[dict]:
    """The bodies inside the box of `e` that no other listed body claims, when together they agree with `e`."""
    claimed = {m["key"] for j, found in enumerate(partners) if j != i for m in found}
    parts = [m for m in free if m["key"] not in claimed and _inside(m, e)]
    if len(parts) > 1 and not differences(_together(parts), e, counts=False, pairing=True):
        return parts
    return []


def identify(listed: List[dict], copies: List[int], measured: List[dict]) -> List[List[str]]:
    """For each body of `listed` (results/<index>.json with its boxes in the world, one entry for each token) the names
    of the measured bodies that certainly are that body: one body, or one for each of its lumps, the largest first. Empty
    when it is not certain. `copies` is how often the result lists each body.

    One body and a set of lumps can both agree with a listed body, when a lump is small. The closer of the two counts.
    """
    expected = [fusion_body(b) for b in listed]
    free = [sc_body(b) for b in measured]
    partners = [geometry_partners(free, e) for e in expected]
    claims = Counter(m["key"] for found in partners for m in found)
    out: List[List[dict]] = []
    for i, (e, found) in enumerate(zip(expected, partners)):
        best = []
        if found and len(found) <= copies[i] and all(claims[m["key"]] == 1 for m in found):
            best = found[:1]
        lumps = _lumps(i, free, e, partners)
        if lumps and (not best or _error(_together(lumps), e) < _error(best[0], e)):
            best = lumps
        out.append(best)
    shared = Counter(m["key"] for parts in out for m in parts)
    return [[m["key"] for m in sorted(parts, key=lambda m: -m["volume"])] if all(shared[m["key"]] == 1 for m in parts)
            else [] for parts in out]
