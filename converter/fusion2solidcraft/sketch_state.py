"""What one sketch build has made so far: its steps and losses, and the SolidCraft ids of the entities it drew."""

from __future__ import annotations

from typing import Collection, Dict, List, Optional, Set, Tuple

from .report import Loss
from .sketch_geometry import norm_type

Step = Dict[str, object]


class SketchSteps:
    """The SolidCraft steps of one sketch, in order, and the losses of what they leave out. `index` is the timeline
    index of the sketch."""

    def __init__(self, index: int):
        self.index = index
        self.steps: List[Step] = []
        self.losses: List[Loss] = []
        self.optional: List[Tuple[Step, tuple]] = []

    def add(self, step: Step, key: Optional[tuple] = None) -> None:
        """Add a step. With a key, SolidCraft can refuse the step, and the next build then does without it."""
        self.steps.append(step)
        if key is not None:
            self.optional.append((step, key))

    def loss(self, code: str, message: str, suggestion: Optional[str] = None) -> None:
        self.losses.append(Loss(code, self.index, message, suggestion))


class SketchIds:
    """The SolidCraft id of each entity that the build drew, by its Fusion id, and the ids that SolidCraft gives the
    next curves of each kind."""

    def __init__(self, curves: Dict[str, dict]):
        self.curves = curves
        self._ids: Dict[str, str] = {}
        self._points: Set[str] = set()
        self._projected: Set[str] = set()
        self._counters = {"l": 0, "c": 0, "a": 0, "e": 0, "s": 0, "n": 0, "w": 0}
        self._unsure: Set[str] = set()
        self.pending: Set[str] = set()
        self._names: Dict[str, str] = {}

    def get(self, fusion_id: str) -> Optional[str]:
        return self._ids.get(fusion_id)

    def next_id(self, kind: str) -> Optional[str]:
        """The id that SolidCraft gives the next curve of this kind, or None when earlier steps made that count unknown."""
        if kind in self._unsure:
            return None
        self._counters[kind] += 1
        return f"{kind}{self._counters[kind]}"

    def forget_counts(self, kinds: Collection[str]) -> None:
        """Make the next ids of these kinds unknown, because a step made an unknown number of such curves."""
        self._unsure |= set(kinds)

    def register(self, fusion_id: str, sc_id: Optional[str]) -> None:
        if sc_id is not None:
            self._ids[fusion_id] = sc_id
        else:
            self.wait([fusion_id])

    def wait(self, fusion_ids: Collection[str]) -> None:
        """These curves are drawn, and their SolidCraft ids show only in the built sketch."""
        self.pending |= set(fusion_ids)

    def waits(self, entities: List[str]) -> bool:
        """True when each entity is known or belongs to a curve whose id shows only in the built sketch."""
        return all(e.partition(".")[0] in self.pending or self.ref(e) is not None for e in entities)

    def found(self, fusion_id: str, sc_id: str, points: Dict[str, str]) -> None:
        """The id of a waiting curve in the built sketch, and the ids of its end and centre points."""
        self._ids[fusion_id] = sc_id
        self.pending.discard(fusion_id)
        self._names.update((f"{fusion_id}.{tail}", point) for tail, point in points.items())

    def taken(self) -> Set[str]:
        return set(self._ids.values())

    def register_point(self, fusion_id: str, sc_id: str) -> None:
        self._ids[fusion_id] = sc_id
        self._points.add(fusion_id)

    def register_projected(self, fusion_id: str, sc_id: Optional[str]) -> None:
        """A curve that sketch.project made. Its numbering is not checked, so the curve map leaves it out."""
        self.register(fusion_id, sc_id)
        self._projected.add(fusion_id)

    def ref(self, entity: str) -> Optional[Tuple[str, bool]]:
        """The SolidCraft reference of a bundle entity, and whether it names a point."""
        if entity == "origin" and entity not in self._ids:
            return "origin", True
        if entity in self._names:
            return self._names[entity], True
        base, dot, tail = entity.partition(".")
        sid = self._ids.get(base)
        if sid is None:
            return None
        if dot and tail == "center" and sid.startswith("s") and norm_type(self.curves[base]["type"]) == "ellipticalarc":
            return None  # the spline that draws an elliptical arc has no center point
        if dot:
            return f"{sid}.{tail}", True
        return sid, base in self._points

    def refs(self, entities: List[str]) -> Optional[List[Tuple[str, bool]]]:
        refs = [self.ref(e) for e in entities]
        return None if any(r is None for r in refs) else refs  # type: ignore[return-value]

    def curve_map(self) -> Dict[str, str]:
        """The SolidCraft id of each curve whose id is known, by Fusion id, without the projected curves."""
        return {k: v for k, v in self._ids.items() if k in self.curves and k not in self._projected}


def free_sketch_name(state, base: str) -> str:
    """The sketch name itself when no sketch has it yet, else `base (2)`, `base (3)` and so on. The numbered names skip the
    names of every sketch in the bundle, so a sketch that comes later still gets its own name."""
    if base not in state.sketch_names:
        return base
    name, n = f"{base} (2)", 2
    while name in state.sketch_names or name in state.bundle_sketch_names:
        n += 1
        name = f"{base} ({n})"
    return name
