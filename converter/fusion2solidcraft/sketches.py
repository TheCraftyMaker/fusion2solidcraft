"""Sketches: one bundle sketch record becomes the SolidCraft steps that draw, constrain and dimension it.

The record shape is defined in schema/sketch.schema.json. A curve whose `projected_from` is null, or that SolidCraft cannot
project, is drawn and fixed.
"""

from __future__ import annotations

from typing import Collection, Dict, List, Optional, Tuple

from .params import ParamMap
from .report import Loss
from .sketch_constraints import ConstraintMapper, Made
from .sketch_curves import BodyName, curve_kind, fixed_id, point_step
from .sketch_draw import CurveDrawer
from .sketch_geometry import clamped, sketch_plane
from .sketch_offsets import OffsetKey, OffsetSteps, find_offsets
from .sketch_patterns import find_patterns
from .sketch_space import SPACE_ON, leaves_plane
from .sketch_state import SketchIds, SketchSteps, Step
from .sketch_surfaces import surface_key, surface_step
from .sketch_text import built_turned, turned_over


class SketchBuild:
    """Builds the steps of one sketch."""

    def __init__(self, index: int, sketch: dict, params: ParamMap, body_name: Optional[BodyName], offset_steps: OffsetSteps):
        turned = built_turned(sketch)
        sketch = turned_over(sketch) if turned else dict(sketch)
        sketch["curves"] = [{**c, "geometry": clamped(c["geometry"])} for c in sketch["curves"]]
        self.sketch, self.params, self.body_name, self.offset_steps = sketch, params, body_name, offset_steps
        self.out = SketchSteps(index)
        self.curves = {c["id"]: c for c in sketch["curves"]}
        self.ids = SketchIds(self.curves)
        offsets = find_offsets(sketch, self.curves)
        self.patterns = find_patterns(sketch, self.curves)
        self.lines: Dict[tuple, Tuple[Optional[str], str]] = {}
        offset_of = {child: off for off in offsets.values() for child in off.children}
        self.drawer = CurveDrawer(self, turned, body_name, offset_of)
        self.mapper = ConstraintMapper(self.out, self.ids, Made(offsets, self.patterns, self.lines), params, offset_steps.formulas)

    def build(self) -> None:
        sketch = self.sketch
        copies = {c for p in self.patterns.values() if p.reason is None for c in p.copies}
        self.out.add({"command": "sketch.create", "params": {"plane": sketch_plane(sketch), "name": sketch["name"]}})
        if any(leaves_plane(c) for c in sketch["curves"]):
            self.out.add(SPACE_ON)
        for curve in sketch["curves"]:
            if curve["id"] not in copies:
                self.drawer.draw(curve)
        for point in sketch["points"]:
            sid = fixed_id(point["id"])
            self.out.add(point_step(point, sid))
            self.ids.register_point(point["id"], sid)
        for record in sketch["constraints"] + sketch["dimensions"]:
            if "surface" in record:
                self._surface(record["surface"])
        for pattern in self.patterns.values():
            self._pattern(pattern)
        self.mapper.map_sketch(sketch)
        self.out.add({"command": "sketch.finish", "params": {}})

    def _surface(self, surface: dict) -> None:
        key = surface_key(surface)
        if key in self.lines:
            return
        step = surface_step(surface, self.body_name)
        if self.offset_steps.refuses(key):
            self.lines[key] = None, self.offset_steps.reason(key)
        elif step is None:
            self.lines[key] = None, "the surface is not flat, so it gives no line in the sketch"
        else:
            sid = self.ids.next_id("l")
            self.lines[key] = sid, "the line of the surface has no known SolidCraft id"
            if sid is not None:
                self.out.add(step, key)

    def _pattern(self, pattern) -> None:
        """The sketch.pattern step, or the copies as Fusion recorded them."""
        if pattern.reason is not None:
            return
        if self.offset_steps.refuses(pattern.key):
            pattern.reason = self.offset_steps.reason(pattern.key)
        step = pattern.step(self.ids, self.params) if pattern.reason is None else None
        if step is None:
            for cid in pattern.copies:
                self.drawer.draw(self.curves[cid])
            return
        self.out.add(step, pattern.key)
        self.ids.wait(pattern.copies)
        self.ids.forget_counts({k for k in (curve_kind(self.curves[c]) for c in pattern.copies) if k})


def sketch_build(
    index: int,
    sketch: dict,
    params: ParamMap,
    body_name: Optional[BodyName] = None,
    offsets: Optional[OffsetSteps] = None,
) -> Tuple[List[Step], List[Loss], Dict[str, str]]:
    """Steps that build one sketch, the losses of what they leave out, and the map from the Fusion id of each curve to
    the curve id that SolidCraft gives it. The map leaves out a curve whose SolidCraft id shows only in the built sketch
    (a chain offset or a pattern made it), as the steps leave out the constraints on it, and every projected curve,
    whose numbering is not checked. The sketch always maps. `body_name` gives the SolidCraft name of a Fusion body
    token, or None for a body that SolidCraft does not have. `offsets` holds the offset steps that are not made (their
    curves are drawn as they are, with the reason in the loss when it maps the key to one) and receives the number of
    curves that Fusion recorded for each offset step that is made. Its `formulas` hold the dimension steps whose value
    is a formula: the refused ones get the recorded value."""
    builder = SketchBuild(index, sketch, params, body_name, offsets or OffsetSteps())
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
    steps, losses, _ = sketch_build(index, sketch, params, body_name, OffsetSteps(refused_offsets))
    return steps, losses
