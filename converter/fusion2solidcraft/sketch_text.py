"""Sketch text: the sketch.text step for a SketchText, and the link that SolidCraft gives its letters.

A sketch whose text is drawn is built turned over: its frame turns 180 degrees about the sketch x axis, so the y axis and
the normal point the other way and every curve keeps its place in the world. Fusion's letters are the letters that SolidCraft
draws in that frame, and the extrude runs along that normal. In the recorded frame the letters are mirrored.
"""

from __future__ import annotations

import copy
import math
from typing import Dict, List, Optional, Tuple

from .mcp_client import McpError
from .session import StepFailed
from .sketch_geometry import norm_type, xy
from .units import cm_to_mm, rad_to_deg

TEXT_MARK = "text#"
TOL_CM = 1e-4
MIN_SHIFT_MM = 1e-6
_KEYS = ("text", "height", "angle", "font")


_VECTORS = ("start", "end", "center", "normal", "major_axis", "reference_vector")
_VECTOR_LISTS = ("control_points", "fit_points")


def is_text(curve: dict) -> bool:
    return norm_type(curve["type"]) == "text"


def _turn(v: list) -> list:
    return [v[0], -v[1], -v[2]] if len(v) == 3 else [v[0], -v[1]]


def built_turned(sketch: dict) -> bool:
    """True when the sketch has a text that is drawn, so SolidCraft builds it turned over."""
    turned = turned_over(sketch)
    return any(is_text(c) and text_step(turned, c) is not None for c in turned["curves"])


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
    for point in out["points"]:
        point["geometry"] = _turn(point["geometry"])
    return out


def _box_corners(sketch: dict, direction: Tuple[float, float]) -> Optional[List[List[float]]]:
    """The four corners of the construction rectangle whose sides are along and square to the text direction, or None
    when the sketch has no such rectangle of four lines."""
    lines = []
    for c in sketch["curves"]:
        g = c["geometry"]
        if norm_type(c["type"]) != "line" or not c.get("construction"):
            continue
        dx, dy = g["end"][0] - g["start"][0], g["end"][1] - g["start"][1]
        length = math.hypot(dx, dy)
        along = abs(dx * direction[1] - dy * direction[0]) <= 1e-6 * length
        square = abs(dx * direction[0] + dy * direction[1]) <= 1e-6 * length
        if length > TOL_CM and (along or square):
            lines.append((g["start"][:2], g["end"][:2]))
    if len(lines) != 4:
        return None
    corners: List[List[float]] = []
    for point in (p for line in lines for p in line):
        for known in corners:
            if math.dist(known, point) <= TOL_CM:
                break
        else:
            corners.append(list(point))
    ends = [p for line in lines for p in line]
    counts = [sum(1 for e in ends if math.dist(e, c) <= TOL_CM) for c in corners]
    return corners if len(corners) == 4 and counts == [2, 2, 2, 2] else None


def text_centre(sketch: dict, curve: dict) -> Optional[List[float]]:
    """The middle (cm) of the text's box, or None when the sketch does not show one text with one box."""
    if sum(1 for c in sketch["curves"] if is_text(c)) != 1:
        return None
    angle = curve["geometry"]["angle"]
    corners = _box_corners(sketch, (math.cos(angle), math.sin(angle)))
    if corners is None:
        return None
    return [sum(c[0] for c in corners) / 4, sum(c[1] for c in corners) / 4]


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


def ink_shift(inspected: dict, link: str, step: dict) -> float:
    """How far (mm) along the text direction the ink of the text with this link lies from the middle that its step asked for.
    `inspected` is the reply of sketch.inspect."""
    params = step["params"]
    angle = math.radians(params["angle"])
    u = (math.cos(angle), math.sin(angle))
    along = []
    for curve in inspected.get("curves", []):
        if curve.get("link") != link:
            continue
        for key in ("start_at", "end_at"):
            if curve.get(key):
                along.append(curve[key][0] * u[0] + curve[key][1] * u[1])
    if not along:
        return 0.0
    return params["at"][0] * u[0] + params["at"][1] * u[1] - (min(along) + max(along)) / 2


def centring_step(sketch_name: str, link: str, step: dict, shift: float) -> dict:
    """The sketch.edit_text step that moves a text by `shift` mm along its direction."""
    angle = math.radians(step["params"]["angle"])
    x, y = step["params"]["at"]
    return {"command": "sketch.edit_text", "params": {
        "sketch": sketch_name, "link": link, "at": [x + shift * math.cos(angle), y + shift * math.sin(angle)]}}


def link_ids(curve_ids: Dict[str, str], steps: List[dict], results: list) -> Dict[str, str]:
    """`curve_ids` with each text mark replaced by the link of the sketch.text step that SolidCraft ran. A text whose step
    gave no link is left out."""
    text_results = [r for s, r in zip(steps, results) if s["command"] == "sketch.text"]
    out = {}
    for fusion_id, sc_id in curve_ids.items():
        if not sc_id.startswith(TEXT_MARK):
            out[fusion_id] = sc_id
            continue
        n = int(sc_id[len(TEXT_MARK):])
        link = text_results[n].get("link") if n < len(text_results) and isinstance(text_results[n], dict) else None
        if link:
            out[fusion_id] = link
    return out


def centre_texts(session, sketch_name: str, steps: List[dict], results: list) -> Optional[str]:
    """Move each text that the steps drew so that its ink is centred on the middle of its text box. Returns the reason when
    SolidCraft refuses, and None otherwise."""
    texts = [(s, r["link"]) for s, r in zip(steps, results)
             if s["command"] == "sketch.text" and isinstance(r, dict) and r.get("link")]
    if not texts:
        return None
    try:
        inspected = session.sketch_inspect(sketch_name)
        edits = [centring_step(sketch_name, link, step, shift) for step, link in texts
                 for shift in [ink_shift(inspected, link, step)] if abs(shift) > MIN_SHIFT_MM]
        if edits:
            session.batch([{"command": "sketch.edit", "params": {"sketch": sketch_name}}, *edits,
                           {"command": "sketch.finish", "params": {}}])
    except (McpError, StepFailed) as err:
        return str(err)
    return None
