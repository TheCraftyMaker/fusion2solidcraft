"""Offsets in a bundle sketch: each Offset constraint paired with its distance dimension, the sketch.offset step that
rebuilds it, and what a sketch build knows about each such step."""

from __future__ import annotations

import math
from typing import Collection, Dict, List, Mapping, Optional, Tuple

from .curve_match import SAME_TOL, closed_loop, free_ends, on_a_curve
from .sketch_geometry import TOL, norm_type, same_extent, side_point, spacing
from .sketch_values import FormulaSteps

OFFSET_DIMENSIONS = ("offset", "offsetcurves")
OffsetKey = Tuple[Tuple[str, ...], object, Tuple[float, ...]]


def offset_key(params: dict) -> OffsetKey:
    """The key of a sketch.offset step: its parent curve ids, its distance and its side point. Two offsets of the same
    curves have different keys when their distance or side differs."""
    return tuple(params["curves"]), params["distance"], tuple(params["side"])


class Offset:
    """One Offset constraint: its parent and child curve ids, its distance dimension, and whether the build made it
    with a sketch.offset step (`ok`) or why not (`reason`)."""

    def __init__(self, parents: List[str], children: List[str], distance: dict, distance_index: int):
        self.parents, self.children = parents, children
        self.distance, self.distance_index = distance, distance_index
        self.tried = False
        self.ok = False
        self.reason = "its curves did not map"

    def trimmed(self, curves: Dict[str, dict]) -> bool:
        """True when the single offset curve does not span its parent, because Fusion trimmed it."""
        parent, child = curves.get(self.parents[0]), curves.get(self.children[0])
        return len(self.parents) == 1 and bool(parent) and bool(child) and not same_extent(parent, child)

    def moved_end(self, curves: Dict[str, dict]) -> bool:
        """True when Fusion moved an open end of an offset chain onto another curve of the sketch: the end lies on that
        curve and not at the offset distance from an open end of the parent chain. sketch.offset keeps the end where the
        offset puts it, so a region that the moved end closes stays open. `trimmed` covers a single curve."""
        value = self.distance.get("value")
        parents = [curves.get(p) for p in self.parents]
        children = [curves.get(c) for c in self.children]
        if len(parents) < 2 or value is None or None in parents or None in children:
            return False
        parent_ends, child_ends = free_ends(parents), free_ends(children)
        if not parent_ends or not child_ends:
            return False
        others = [c for cid, c in curves.items() if cid not in self.children]
        return any(abs(min(math.dist(end, p) for p in parent_ends) - abs(value)) > SAME_TOL and on_a_curve(end, others)
                   for end in child_ends)

    def step_params(self, curves: Dict[str, dict], parents: List[str], distance, first_kind: str) -> Dict[str, object]:
        """The sketch.offset params, for the SolidCraft ids of the parent curves and the distance value."""
        first = curves[self.children[0]]
        params: Dict[str, object] = {"curves": parents, "distance": distance, "side": side_point(first, first_kind)}
        if len(self.parents) == 1 or not closed_loop([curves[p] for p in self.parents if p in curves]):
            # Without this SolidCraft offsets the whole chain that the curves touch, and Fusion offsets only these.
            params["chain"] = False
        return params


def find_offsets(sketch: dict, curves: Dict[str, dict]) -> Dict[int, Offset]:
    """Pair each Offset constraint with its distance dimension, by constraint index. A dimension that lists a parent and
    a child curve names its constraint. Fusion writes an OffsetCurves dimension with no entities: such dimensions drive
    the constraints that no listed dimension names, in order, and only when there are as many of one as of the other."""
    found: Dict[int, Offset] = {}
    offset_dims = [(di, d) for di, d in enumerate(sketch["dimensions"]) if norm_type(d["type"]) in OFFSET_DIMENSIONS]
    constraints = [(ci, c) for ci, c in enumerate(sketch["constraints"]) if norm_type(c["type"]) == "offset"]
    for ci, con in constraints:
        ents = con["entities"]
        for di, dim in offset_dims:
            d = dim["entities"]
            if len(d) >= 2 and d[0] in ents and d[1] in ents:
                # The dimension lists [parent, first child]; a dimension that lists every curve splits them in half.
                cut = ents.index(d[1]) if len(d) == 2 else len(ents) // 2
                if cut > 0:
                    found[ci] = Offset(ents[:cut], ents[cut:], dim, di)
                break
    unpaired = [(ci, c["entities"]) for ci, c in constraints if ci not in found]
    free = [(di, d) for di, d in offset_dims if not d["entities"]]
    if len(unpaired) == len(free):
        for (ci, ents), (di, dim) in zip(unpaired, free):
            if len(ents) >= 2 and len(ents) % 2 == 0:
                off = Offset(ents[: len(ents) // 2], ents[len(ents) // 2:], dim, di)
                if _spacing_matches(off, curves):
                    found[ci] = off
    return found


def _spacing_matches(off: Offset, curves: Dict[str, dict]) -> bool:
    """True unless a child's spacing to its nearest measurable parent differs from the dimension value. The order
    pairing of an OffsetCurves dimension with no entities is only a guess, and a wrong pair gives a wrong distance."""
    value = off.distance.get("value")
    if value is None:
        return True
    parents = [curves[p] for p in off.parents if p in curves]
    for child in (curves[c] for c in off.children if c in curves):
        spacings = [s for s in (spacing(p, child) for p in parents) if s is not None]
        if spacings and abs(min(spacings) - abs(value)) > TOL:
            return False
    return True


class OffsetSteps:
    """The sketch.offset steps of one sketch build, by offset_key. `refused` holds the steps that are drawn as Fusion
    recorded them instead, and maps each one to its reason when it is a mapping. `counts` receives the number of curves
    that Fusion recorded for each step that the build makes. `formulas` does the same for the dimension steps whose value is a
    formula. `join` is False when the sketch does not build with its curve ends joined."""

    def __init__(self, refused: Collection[OffsetKey] = (), counts: Optional[Dict[OffsetKey, int]] = None,
                 formulas: Optional[FormulaSteps] = None, join: bool = True):
        self.refused = refused
        self.counts = counts if counts is not None else {}
        self.formulas = formulas or FormulaSteps()
        self.join = join

    def refuses(self, key: OffsetKey) -> bool:
        return key in self.refused

    def reason(self, key: OffsetKey) -> str:
        """Why the refused step with this key is drawn as recorded."""
        if isinstance(self.refused, Mapping):
            return self.refused[key]
        return "SolidCraft refused the offset"
