"""Sketch text: the sketch.text step for a SketchText, and the link that SolidCraft gives its letters.

SolidCraft has no mirrored text. A sketch whose letters are mirrored in the recorded frame is built turned over: its frame turns
180 degrees about the sketch x axis, so the y axis and the normal point the other way and every curve keeps its place in the
world. The letters read correctly in that frame.

The first two lines of a text box give the frame of the text. When they turn clockwise, the text faces the back of the sketch:
its letters are mirrored, and Fusion extrudes them against the sketch normal. A flip mirrors the letters and leaves the
extrude direction as it is.
"""

from __future__ import annotations

import copy
import math
from typing import Dict, Optional, Tuple

from .sketch_geometry import xy
from .sketch_text_box import faces_back, is_text, text_centre
from .units import cm_to_mm, rad_to_deg

TEXT_MARK = "text#"
_KEYS = ("text", "height", "angle", "font")
_ALIGN = ("left", "center", "right")
BOLD, ITALIC, UNDERLINE = 1, 2, 4  # the bits of a Fusion text style
OTHER_WAY = "its letters are mirrored in the frame in which the sketch is built, and SolidCraft has no mirrored text"

_VECTORS = ("start", "end", "center", "normal", "major_axis", "reference_vector", "apex")
_VECTOR_LISTS = ("control_points", "fit_points")


def _turn(v: list) -> list:
    return [v[0], -v[1], -v[2]] if len(v) == 3 else [v[0], -v[1]]


def _mirrored(sketch: dict, curve: dict) -> bool:
    across, up = curve["geometry"].get("flip") or (False, False)
    return faces_back(sketch, curve) != (across != up)


def _on_path(curve: dict) -> bool:
    return (curve["geometry"].get("layout") or {}).get("kind") not in (None, "box")


def built_turned(sketch: dict) -> bool:
    """True when SolidCraft builds the sketch turned over, because the letters of its first drawn text are mirrored."""
    for curve in sketch["curves"]:
        if is_text(curve) and ("layout" in curve["geometry"] or text_step(sketch, curve) is not None):
            return not _on_path(curve) and _mirrored(sketch, curve)
    return False


def turned_over(sketch: dict) -> dict:
    """A copy of the sketch record in the frame turned 180 degrees about the sketch x axis. Positions in the world, such as
    the point of an edge that a curve is projected from, stay as they are."""
    out = copy.deepcopy(sketch)
    t = out["transform"]
    for i in (1, 5, 9):
        t[i] = -t[i]
    for curve in out["curves"]:
        g = curve["geometry"]
        for key in _VECTORS:
            if isinstance(g.get(key), list):
                g[key] = _turn(g[key])
        for key in _VECTOR_LISTS:
            if isinstance(g.get(key), list):
                g[key] = [_turn(p) for p in g[key]]
        if is_text(curve) and isinstance(g.get("angle"), (int, float)):
            g["angle"] = -g["angle"]
        if g.get("ink"):
            g["ink"] = [g["ink"][0], -g["ink"][3], g["ink"][2], -g["ink"][1]]
    for point in out["points"]:
        point["geometry"] = _turn(point["geometry"])
    return out


def text_step(sketch: dict, curve: dict) -> Optional[dict]:
    """The sketch.text step of a SketchText, or None when the record lacks what the step needs."""
    g = curve["geometry"]
    if any(g.get(k) is None for k in _KEYS):
        return None
    centre = text_centre(sketch, curve)
    if centre is None:
        return None
    return {"command": "sketch.text", "params": {
        "text": g["text"], "at": xy(centre), "height": cm_to_mm(g["height"]), "angle": rad_to_deg(g["angle"]), "font": g["font"],
        "align": "center", "vertical_align": "middle"}}


def placed_step(sketch: dict, curve: dict, turned: bool, ref) -> Tuple[Optional[dict], str]:
    """The sketch.text step of a SketchText, or None and the reason. `turned` says that the sketch is built turned over, and
    `ref` gives the SolidCraft id of a curve."""
    g = curve["geometry"]
    layout = g.get("layout")
    if layout is None:
        return text_step(sketch, curve), ("the record has no position, and the sketch has no text box with a point on its left "
                                          "side")
    params: Dict[str, object] = {"text": g["text"], "at": [0.0, 0.0], "height": cm_to_mm(g["height"]), "font": g["font"],
                                 "align": _ALIGN[layout.get("horizontal", 1)]}
    style = g.get("style") or 0
    params.update((name, True) for name, bit in (("bold", BOLD), ("italic", ITALIC)) if style & bit)
    if layout["kind"] == "box":
        if _mirrored(sketch, curve):
            return None, OTHER_WAY
        return _in_box(sketch, g, layout, params), "its box is not in the sketch"
    if turned or any(g.get("flip") or []):
        return None, OTHER_WAY
    path = ref(layout["path"]) if isinstance(layout.get("path"), str) else None
    if layout["kind"] != "along_path" or path is None:
        return None, "SolidCraft does not spread a text over a path, or its path is not a curve of the sketch"
    if layout.get("spacing"):
        return None, "the extra space between the letters of a text on a path has no SolidCraft value"
    params.update(path=path[0], vertical_align="baseline" if layout.get("above") else "top")
    return {"command": "sketch.text", "params": params}, ""


def _in_box(sketch: dict, g: dict, layout: dict, params: Dict[str, object]) -> Optional[dict]:
    """The text in the middle of its box, along the first line of the box. `fit_texts` then moves it to its recorded ink. A text
    of several lines keeps its alignment, because the alignment sets the place of the lines beside each other."""
    sides = [c["geometry"] for cid in layout["box"] for c in sketch["curves"] if c["id"] == cid]
    if len(sides) != 4:
        return None
    base = sides[0]
    angle = math.atan2(base["end"][1] - base["start"][1], base["end"][0] - base["start"][0])
    if (g.get("flip") or [False])[0]:
        angle += math.pi
    centre = [sum(s[k][i] for s in sides for k in ("start", "end")) / 8 for i in (0, 1)]
    params.update(at=xy(centre), angle=rad_to_deg(angle), vertical_align="middle")
    if "\n" not in g["text"]:
        params["align"] = "center"
    return {"command": "sketch.text", "params": params}
