"""Draws the curves of a bundle sketch as SolidCraft steps, each one with the id that later steps use."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from .curve_match import same_curve
from .report import FEATURE_NOT_SUPPORTED
from .sketch_curves import NAMED_KINDS, BodyName, curve_kind, draw_step, fixed_id, project_ref, use_point
from .sketch_entities import Joins
from .sketch_offsets import Offset, OffsetSteps, offset_key
from .sketch_space import is_sampled, leaves_plane, space_step
from .sketch_state import SketchIds, SketchSteps
from .sketch_text import TEXT_MARK, UNDERLINE, placed_step
from .sketch_text_box import is_text
from .sketch_values import dimension_value
from .units import cm_to_mm


class CurveDrawer:
    """Adds the steps of the sketch curves to `out`. `turned` says that the sketch is built turned over, and `offset_of` gives
    the offset that makes a curve."""

    def __init__(self, build, turned: bool, body_name: Optional[BodyName], offset_of: Dict[str, Offset]):
        self.sketch, self.curves, self.params = build.sketch, build.curves, build.params
        self.out: SketchSteps = build.out
        self.ids: SketchIds = build.ids
        self.offset_steps: OffsetSteps = build.offset_steps
        self.turned, self.body_name, self.offset_of = turned, body_name, offset_of
        records = self.sketch["constraints"] + self.sketch["dimensions"]
        self.named = {e.partition(".")[0] for rec in records for e in rec["entities"]}
        self.joins = Joins(self.sketch, self.offset_steps.join)
        self.projected: Set[Tuple[str, Tuple[float, ...]]] = set()
        self.fixed_drawn: List[Tuple[dict, str]] = []
        self.inks: List[Optional[List[float]]] = []  # the recorded ink box in mm of each text step

    def draw(self, curve: dict) -> None:
        if self._made_by_offset(curve):
            return
        if is_text(curve):
            self._text(curve)
            return
        if leaves_plane(curve):
            self._space_curve(curve)
            return
        kind = curve_kind(curve)
        if kind is None:
            self._not_drawn(curve, f"has type {curve['type']}, which has no SolidCraft sketch command")
            return
        construction = bool(curve.get("construction"))
        source = curve.get("projected_from")
        ref = project_ref(source, self.body_name)
        key = ("edge", tuple(ref["edge"])) if ref is not None else None
        if ref is not None and key not in self.projected:
            self.projected.add(key)
            params: Dict[str, object] = {"ref": ref}
            if construction:
                params["construction"] = True
            self.out.add({"command": "sketch.project", "params": params})
            self.ids.register_projected(curve["id"], self.ids.next_id(kind))
            return
        fixed = bool(curve.get("reference") or source is not None)
        twin = self._fixed_twin(curve) if fixed else None
        if twin is not None:
            # A face projection records an edge once for each face beside it. SolidCraft makes a region between two
            # copies, so the copy is left out and its id names the curve already drawn.
            self.ids.register(curve["id"], twin)
            return
        sid = fixed_id(curve["id"]) if kind in NAMED_KINDS else self.ids.next_id(kind)
        self._draw(curve, kind, sid, construction)
        if sid is not None and fixed:
            self.out.add({"command": "sketch.constraint.fix", "params": {"entities": [sid], "fixed": True}})
            self.fixed_drawn.append((curve, sid))

    def _draw(self, curve: dict, kind: str, sid: Optional[str], construction: bool) -> None:
        step = draw_step(curve, kind, sid, construction)
        if kind in ("l", "a", "s", "n"):
            for tail in ("start", "end"):
                end = f"{curve['id']}.{tail}"
                point = self.joins.drawn(end)
                if point is not None and point != f"{sid}.start":
                    use_point(step, tail, point)
                elif sid is not None:
                    self.joins.add(end, f"{sid}.{tail}")
        self.out.add(step)
        self.ids.register(curve["id"], sid)

    def _space_curve(self, curve: dict) -> None:
        key = ("space", curve["id"])
        if self.offset_steps.refuses(key):
            self._not_drawn(curve, f"is not drawn: {self.offset_steps.reason(key)}")
            return
        sid = fixed_id(curve["id"])
        step = space_step(curve, sid, self.sketch["transform"])
        if step is None:
            self._not_drawn(curve, "leaves the sketch plane, and SolidCraft has no such curve in space")
            return
        self.out.add(step, key)
        self.ids.register(curve["id"], self.ids.next_id("w") if is_sampled(curve) else sid)
        if is_sampled(curve):
            self.out.loss(FEATURE_NOT_SUPPORTED, f"sketch curve {curve['id']} leaves the sketch plane: SolidCraft draws a spline "
                          "through points on it, not its exact form", "Check the features that use this curve.")
        if curve.get("construction") or curve.get("reference") or curve.get("projected_from"):
            self.out.loss(FEATURE_NOT_SUPPORTED, f"sketch curve {curve['id']} leaves the sketch plane: SolidCraft draws it as a normal "
                          "curve, not as a construction or reference curve", "Check the features that use this sketch.")

    def _not_drawn(self, curve: dict, why: str) -> None:
        self.out.loss(FEATURE_NOT_SUPPORTED, f"sketch curve {curve['id']} {why}", "Check the features that use this sketch.")

    def _text(self, curve: dict) -> None:
        key = ("text", curve["id"])
        step, why = placed_step(self.sketch, curve, self.turned, self.ids.ref)
        if self.offset_steps.refuses(key):
            step, why = None, self.offset_steps.reason(key)
        if step is None:
            self.out.loss(FEATURE_NOT_SUPPORTED, f"sketch text {curve['id']} is not drawn: {why}",
                          "Check the features that use this sketch.")
            return
        if (curve["geometry"].get("style") or 0) & UNDERLINE:
            self.out.loss(FEATURE_NOT_SUPPORTED, f"sketch text {curve['id']} has no underline: SolidCraft does not draw one",
                          "Draw the underline in SolidCraft if the text needs it.")
        self.ids.register(curve["id"], f"{TEXT_MARK}{len(self.inks)}")
        ink = curve["geometry"].get("ink")
        self.inks.append([cm_to_mm(x) for x in ink] if ink else None)
        self.out.add(step, key)
        self.ids.forget_counts("lacs")

    def _fixed_twin(self, curve: dict) -> Optional[str]:
        """The SolidCraft id of a fixed curve already drawn that is the same curve, when no constraint or dimension names
        this one."""
        if curve["id"] in self.named:
            return None
        construction = bool(curve.get("construction"))
        for other, sid in self.fixed_drawn:
            if bool(other.get("construction")) == construction and same_curve(other, curve):
                return sid
        return None

    def _made_by_offset(self, curve: dict) -> bool:
        """True when a sketch.offset step makes the curve. The first curve of an offset that the build meets tries it."""
        off = self.offset_of.get(curve["id"])
        if off is None:
            return False
        if not off.tried:
            off.tried = True
            reason = self._offset(off)
            off.ok = reason is None
            if reason is not None:
                off.reason = reason
        return off.ok

    def _offset(self, off: Offset) -> Optional[str]:
        """Add the sketch.offset step for `off` and return None, or return why the curves are drawn as recorded."""
        parents = [self.ids.get(p) for p in off.parents]
        if any(p is None for p in parents):
            return "a parent curve was not drawn"
        kinds = [curve_kind(self.curves[c]) for c in off.children if c in self.curves]
        if len(kinds) != len(off.children) or None in kinds:
            return "an offset curve has no SolidCraft sketch command"
        distance = dimension_value(off.distance, self.params, recorded=True)
        if distance is None:
            return "the distance has no value"
        if off.trimmed(self.curves):
            return "Fusion trimmed the offset curve"
        if off.moved_end(self.curves):
            return "Fusion moved an end of the offset curves to meet another curve"
        params = off.step_params(self.curves, parents, distance, kinds[0])
        key = offset_key(params)
        if self.offset_steps.refuses(key):
            return self.offset_steps.reason(key)
        self.out.add({"command": "sketch.offset", "params": params})
        self.offset_steps.counts[key] = len(off.children)
        if len(off.parents) == 1 and len(off.children) == 1:
            self.ids.register(off.children[0], self.ids.next_id(kinds[0]))
        else:
            # A chain or loop can give SolidCraft other curves than Fusion's children, so the child ids show only in the built
            # sketch, and no later id of the kinds that the offset may have made is known.
            self.ids.wait(off.children)
            self.ids.forget_counts({"l", "a"} | set(kinds))
        return None
