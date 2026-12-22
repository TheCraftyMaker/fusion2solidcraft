"""The check of a feature: SolidCraft's bodies against the bodies that Fusion recorded after that feature."""

from __future__ import annotations

from typing import Dict, List, NamedTuple, Optional

VOLUME_REL = 1e-4
AREA_REL = 1e-3
BBOX_MM = 0.01
# The pairing limits of the shape check. A body that misses VOLUME_REL or AREA_REL but stays inside these limits, with the
# bounding box unchanged, is only a candidate: it passes when the surface deviation proves the shape (see shape_check.py).
PAIRING_VOLUME_REL = 1e-2
PAIRING_AREA_REL = 1e-2


class CheckOutcome(NamedTuple):
    ok: bool
    reasons: List[str]
    pairs: Dict[str, str] = {}
    notes: List[str] = []


def _flat_bbox(bbox) -> List[float]:
    """[minx, miny, minz, maxx, maxy, maxz] from a flat list, a [[min], [max]] pair or a {min, max} dict."""
    if isinstance(bbox, dict):
        flat = list(bbox["min"]) + list(bbox["max"])
    elif len(bbox) == 2 and isinstance(bbox[0], (list, tuple)):
        flat = list(bbox[0]) + list(bbox[1])
    else:
        flat = list(bbox)
    if len(flat) != 6:
        raise ValueError(f"a bounding box has 6 numbers, not {len(flat)}: {bbox!r}")
    return flat


def fusion_body(body: dict) -> dict:
    """A result body of the bundle in SolidCraft's units (mm)."""
    return {
        "key": body.get("token"),
        "label": body.get("name", body.get("token")),
        "faces": body["faces"],
        "edges": body["edges"],
        "volume": body["volume_cm3"] * 1000.0,
        "area": body["area_cm2"] * 100.0,
        "bbox": [v * 10.0 for v in _flat_bbox(body["bbox_cm"])],
    }


def sc_body(body: dict) -> dict:
    """A body as SolidCraft's `measure` reports it."""
    return {
        "key": body["name"],
        "label": body["name"],
        "faces": body["faces"],
        "edges": body["edges"],
        "volume": body["volume_mm3"] or 0.0,  # None for an open (surface) body, which Fusion records as 0
        "area": body["area_mm2"],
        "bbox": _flat_bbox(body["bbox"]),
    }


def _relative(measured: float, expected: float) -> float:
    return abs(measured - expected) / max(abs(expected), 1e-9)


def count_differences(m: dict, e: dict) -> List[str]:
    """The face and edge counts of the measured body m that are not the counts of the expected body e."""
    return [f"{kind} {m[kind]}, Fusion {e[kind]}" for kind in ("faces", "edges") if m[kind] != e[kind]]


def size_differences(m: dict, e: dict, volume_rel: float = VOLUME_REL, area_rel: float = AREA_REL) -> List[str]:
    """The volume and area of the measured body m that differ from the expected body e by more than the relative limits."""
    out = []
    if _relative(m["volume"], e["volume"]) > volume_rel:
        out.append(f"volume {m['volume']:.6g} mm3, Fusion {e['volume']:.6g} mm3 (limit relative {volume_rel:g})")
    if _relative(m["area"], e["area"]) > area_rel:
        out.append(f"area {m['area']:.6g} mm2, Fusion {e['area']:.6g} mm2 (limit relative {area_rel:g})")
    return out


def differences(m: dict, e: dict, counts: bool = True, pairing: bool = False) -> List[str]:
    """What keeps the measured body m from being a partner of the expected body e. Empty when it is one.
    With counts=False only the volume, the area and the bounding box decide. With pairing=True the volume and area
    limits are the wider PAIRING_* limits."""
    out = count_differences(m, e) if counts else []
    if pairing:
        out += size_differences(m, e, PAIRING_VOLUME_REL, PAIRING_AREA_REL)
    else:
        out += size_differences(m, e)
    worst = max(abs(a - b) for a, b in zip(m["bbox"], e["bbox"]))
    if worst > BBOX_MM:
        out.append(f"bounding box off by {worst:.4g} mm (limit {BBOX_MM:g} mm)")
    return out


def geometry_partners(free: List[dict], e: dict) -> List[dict]:
    """The measured bodies that agree with the expected body e in volume, area and bounding box. The counts of faces
    and edges do not decide here: they only describe how the CAD system split the same shape. The pairing limits apply,
    because a feature may pass the per-feature shape check with a small volume difference and the shape proof follows."""
    return [m for m in free if not differences(m, e, counts=False, pairing=True)]


def compare(measured: List[dict], expected: List[dict], hints: Optional[Dict[str, str]] = None,
            counts: bool = True, pairing: bool = False) -> CheckOutcome:
    """Pair each expected body with a measured partner. Both lists are in the normalized form of fusion_body and
    sc_body. `hints` maps an expected key to the measured key to try first. With counts=False the face and edge counts
    do not decide. With pairing=True the wider pairing limits apply."""
    hints = hints or {}
    if len(measured) != len(expected):
        return CheckOutcome(False, [f"body count {len(measured)} in SolidCraft, {len(expected)} in Fusion"])
    free = list(measured)
    pairs: Dict[str, str] = {}
    reasons: List[str] = []
    for e in expected:
        order = sorted(free, key=lambda m: (m["key"] != hints.get(e["key"]), _relative(m["volume"], e["volume"])
                                            if pairing else 0))
        partner = next((m for m in order if not differences(m, e, counts, pairing)), None)
        if partner is None:
            nearest = min(free, key=lambda m: _relative(m["volume"], e["volume"]))
            reasons.append(f"{e['label']}: no partner; nearest {nearest['label']}: "
                           + "; ".join(differences(nearest, e, counts, pairing)))
            continue
        free.remove(partner)
        pairs[e["key"]] = partner["key"]
    return CheckOutcome(not reasons, reasons, pairs if not reasons else {})


def check_result(measured: dict, expected: dict, names: Optional[Dict[str, str]] = None,
                 counts: bool = True, pairing: bool = False) -> CheckOutcome:
    """Check measured ({"bodies": [measure bodies]}) against expected (results/<index>.json).

    Passes when the body count is the same and each Fusion body has a SolidCraft partner with the same face and edge
    count, the volume within a relative 1e-4, the area within a relative 1e-3 and the bounding box within 0.01 mm.
    `pairs` maps each Fusion token to its partner's SolidCraft name. `names` maps tokens to names to try first.
    With counts=False the face and edge counts are not compared. With pairing=True the volume and area limits are the
    wider PAIRING_* limits.
    """
    return compare(
        [sc_body(b) for b in measured["bodies"]], [fusion_body(b) for b in expected["bodies"]], names, counts, pairing
    )
