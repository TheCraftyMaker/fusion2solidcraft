"""Sketch patterns: the sketch.pattern step of a RectangularPattern or CircularPattern constraint."""

from __future__ import annotations

from typing import Dict, List, Optional

from .params import ParamMap
from .sketch_geometry import norm_type
from .sketch_late import can_find
from .sketch_state import SketchIds, Step
from .units import cm_to_mm, is_formula, rad_to_deg

KINDS = {"rectangularpattern": "rectangular", "circularpattern": "circular"}


class Pattern:
    """One pattern constraint. `reason` says why its copies are drawn as recorded, and is None while a step can make them."""

    def __init__(self, index: int, constraint: dict, curves: Dict[str, dict]):
        self.index, self.constraint = index, constraint
        self.kind = KINDS[norm_type(constraint["type"])]
        self.settings = constraint.get("pattern")
        self.key = ("pattern", index)
        self.reason = self._unfit(curves)

    @property
    def copies(self) -> List[str]:
        return self.settings["created"] if self.settings else []

    def _unfit(self, curves: Dict[str, dict]) -> Optional[str]:
        s = self.settings
        if s is None:
            return "the bundle does not record its count and spacing; export the design again with the current add-in"
        if any(s["suppressed"]):
            return "SolidCraft cannot leave out an instance of a sketch pattern"
        counts = [d["quantity"]["value"] for d in s["directions"]] if "directions" in s else [s["quantity"]["value"]]
        total = 1
        for count in counts:
            total *= round(count)
        if len(s["created"]) != (total - 1) * len(self.constraint["entities"]) or total < 2:
            return "the bundle records another number of copies than the pattern makes"
        if not all(c in curves and can_find(curves[c]) for c in s["created"]):
            return "it copies a sketch point or a curve whose place the converter cannot check in the built sketch"
        return None

    def step(self, ids: SketchIds, params: ParamMap) -> Optional[Step]:
        """The step on the curves that the build drew. Sets `reason` and returns None when it cannot be made."""
        refs = ids.refs(self.constraint["entities"])
        values = None if refs is None else (_rectangular if self.kind == "rectangular" else _circular)(self.settings, ids, params)
        if values is None:
            self.reason = "a curve, its center or a direction has no known SolidCraft id, or a value does not convert"
            return None
        return {"command": "sketch.pattern." + self.kind, "params": {"entities": [r[0] for r in refs], **values}}


def find_patterns(sketch: dict, curves: Dict[str, dict]) -> Dict[int, Pattern]:
    """The pattern constraints of a sketch by constraint index."""
    return {i: Pattern(i, c, curves) for i, c in enumerate(sketch["constraints"]) if norm_type(c["type"]) in KINDS}


def _count(quantity: dict, params: ParamMap):
    return round(quantity["value"]) if is_formula(quantity["expression"]) else params.convert(quantity["expression"])


def _length(distance: dict, params: ParamMap):
    return f"{cm_to_mm(distance['value'])} mm" if is_formula(distance["expression"]) else params.convert(distance["expression"])


def _rectangular(settings: dict, ids: SketchIds, params: ParamMap) -> Optional[dict]:
    out: Dict[str, object] = {}
    for n, direction in enumerate(settings["directions"]):
        if n and round(direction["quantity"]["value"]) == 1:
            continue
        # The first direction has the plain field names for count and spacing, and a 1 in the others.
        suffix, number = ("2", "2") if n else ("", "1")
        count, distance = _count(direction["quantity"], params), _length(direction["distance"], params)
        if count is None or distance is None:
            return None
        out["count" + suffix] = count
        if direction["entity"] is not None:
            line = ids.ref(direction["entity"])
            if line is None:
                return None
            out["direction" + suffix] = line[0]
        if settings["distance_type"] == "spacing":
            out["spacing" + suffix] = distance
        else:
            out.update({"distance" + number: "count_extent", "extent" + number: distance})
        if direction["symmetric"]:
            out["alignment" + suffix] = "center"
    return out


def _circular(settings: dict, ids: SketchIds, params: ParamMap) -> Optional[dict]:
    center = ids.ref(settings["center"]) if settings["center"] else None
    count = _count(settings["quantity"], params)
    angle = settings["angle"]
    turn = f"{rad_to_deg(angle['value'])} deg" if is_formula(angle["expression"]) else params.convert(angle["expression"])
    if center is None or count is None or turn is None:
        return None
    out = {"center": center[0], "count": count, "angle": turn}
    if settings["symmetric"]:
        out["alignment"] = "center"
    return out
