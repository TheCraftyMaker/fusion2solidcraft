"""Sketches: one bundle sketch record becomes the SolidCraft steps that draw, constrain and dimension it.

The record shape is defined in schema/sketch.schema.json. A curve whose `projected_from` is null, or that SolidCraft cannot
project, is drawn and fixed.
"""

from __future__ import annotations

from typing import Collection, Dict, List, Optional, Set, Tuple

from .params import ParamMap
from .report import FEATURE_NOT_SUPPORTED, Loss
from .sketch_constraints import ConstraintMapper, dimension_value
from .sketch_curves import NAMED_KINDS, BodyName, curve_kind, draw_step, fixed_id, point_step, project_ref
from .sketch_geometry import sketch_plane
from .sketch_offsets import Offset, OffsetKey, OffsetSteps, find_offsets, offset_key
from .sketch_state import SketchIds, SketchSteps, Step


class _Builder:
    def __init__(self, index: int, sketch: dict, params: ParamMap, body_name: Optional[BodyName], offset_steps: OffsetSteps):
        self.sketch, self.params, self.body_name, self.offset_steps = sketch, params, body_name, offset_steps
        self.out = SketchSteps(index)
        self.curves = {c["id"]: c for c in sketch["curves"]}
        self.ids = SketchIds(self.curves)
        self.projected: Set[Tuple[str, Tuple[float, ...]]] = set()
        self.offsets = find_offsets(sketch, self.curves)
        self.offset_of = {child: off for off in self.offsets.values() for child in off.children}

    def build(self) -> None:
        sketch = self.sketch
        self.out.add({"command": "sketch.create", "params": {"plane": sketch_plane(sketch), "name": sketch["name"]}})
        for curve in sketch["curves"]:
            self._curve(curve)
        for point in sketch["points"]:
            sid = fixed_id(point["id"])
            self.out.add(point_step(point, sid))
            self.ids.register_point(point["id"], sid)
        ConstraintMapper(self.out, self.ids, self.offsets, self.params).map_sketch(sketch)
        self.out.add({"command": "sketch.finish", "params": {}})

    def _curve(self, curve: dict) -> None:
        if self._made_by_offset(curve):
            return
        kind = curve_kind(curve)
        if kind is None:
            self.out.loss(
                FEATURE_NOT_SUPPORTED,
                f"sketch curve {curve['id']} has type {curve['type']}, which has no SolidCraft sketch command",
                "Check the features that use this sketch.",
            )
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
        sid = fixed_id(curve["id"]) if kind in NAMED_KINDS else self.ids.next_id(kind)
        self.out.add(draw_step(curve, kind, sid, construction))
        self.ids.register(curve["id"], sid)
        if sid is not None and (curve.get("reference") or source is not None):
            self.out.add({"command": "sketch.constraint.fix", "params": {"entities": [sid], "fixed": True}})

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
        distance = dimension_value(off.distance, self.params)
        if distance is None:
            return "the distance has no value"
        if off.trimmed(self.curves):
            return "Fusion trimmed the offset curve"
        params = off.step_params(self.curves, parents, distance, kinds[0])
        key = offset_key(params)
        if self.offset_steps.refuses(key):
            return self.offset_steps.reason(key)
        self.out.add({"command": "sketch.offset", "params": params})
        self.offset_steps.counts[key] = len(off.children)
        if len(off.parents) == 1 and len(off.children) == 1:
            self.ids.register(off.children[0], self.ids.next_id(kinds[0]))
        else:
            # A chain or loop can give SolidCraft other curves than Fusion's children, so the child ids stay unknown
            # and so does every later id of the kinds that the offset may have made.
            self.ids.forget_counts({"l", "a"} | set(kinds))
        return None


def sketch_build(
    index: int,
    sketch: dict,
    params: ParamMap,
    body_name: Optional[BodyName] = None,
    refused_offsets: Collection[OffsetKey] = (),
    offset_counts: Optional[Dict[OffsetKey, int]] = None,
) -> Tuple[List[Step], List[Loss], Dict[str, str]]:
    """Steps that build one sketch, the losses of what they leave out, and the map from the Fusion id of each curve to the
    curve id that SolidCraft gives it. The map leaves out a curve whose SolidCraft id is not known (an offset of a chain made
    it) and every projected curve, whose numbering is not checked. The sketch always maps. `body_name` gives the SolidCraft
    name of a Fusion body token, or None for a body that SolidCraft does not have. An offset whose `offset_key` is in
    `refused_offsets` is not made: its curves are drawn as they are, and a mapping from that key to a reason puts the reason
    into the loss. `offset_counts`, when given, receives the number of curves that Fusion recorded for each offset step, by
    its `offset_key`."""
    builder = _Builder(index, sketch, params, body_name, OffsetSteps(refused_offsets, offset_counts))
    builder.build()
    return builder.out.steps, builder.out.losses, builder.ids.curve_map()


def sketch_steps(
    index: int,
    sketch: dict,
    params: ParamMap,
    body_name: Optional[BodyName] = None,
    refused_offsets: Collection[OffsetKey] = (),
) -> Tuple[List[Step], List[Loss]]:
    """`sketch_build` without the curve map."""
    steps, losses, _ = sketch_build(index, sketch, params, body_name, refused_offsets)
    return steps, losses
