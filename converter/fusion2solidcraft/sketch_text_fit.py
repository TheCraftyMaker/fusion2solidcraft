"""The texts of a built sketch: the links of their letters, and their fit to the ink that Fusion recorded (the letter height, the
letter spacing and the place)."""

from __future__ import annotations

import math
from typing import Dict, List, Optional

from .mcp_client import McpError
from .session import StepFailed
from .sketch_text import TEXT_MARK

MIN_SHIFT_MM = 1e-6
MIN_SPACING_MM = 1e-3
PROBE = "text height probe"
MAX_CAP_ERROR = 0.05
MAX_SIZE_ERROR_MM = 0.01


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


def _ink_box(inspected: dict, link: str) -> Optional[List[float]]:
    """The box around the ends of the letter curves of the text with this link, in mm, or None when it has none."""
    ends = []
    for curve in inspected.get("curves", []):
        if curve.get("link") == link:
            ends += [curve[k] for k in ("start_at", "end_at") if curve.get(k)] or (curve.get("points_at") or [])[::max(
                len(curve.get("points_at") or []) - 1, 1)]
    if not ends:
        return None
    xs, ys = [p[0] for p in ends], [p[1] for p in ends]
    return [min(xs), min(ys), max(xs), max(ys)]


def _spacing_edit(step: dict, ink: List[float], built: List[float]) -> Optional[dict]:
    """The extra space between letters that makes the text as wide as recorded. The box grows by one space for each gap,
    along the text direction."""
    params = step["params"]
    gaps, angle = len(params["text"]) - 1, math.radians(params["angle"])
    if gaps < 1 or "\n" in params["text"]:
        return None
    axis = 0 if abs(math.cos(angle)) >= abs(math.sin(angle)) else 1
    missing = (ink[axis + 2] - ink[axis]) - (built[axis + 2] - built[axis])
    space = missing / (gaps * abs((math.cos(angle), math.sin(angle))[axis]))
    return {"letter_spacing": space} if abs(space) > MIN_SPACING_MM else None


def _place_edit(step: dict, ink: List[float], built: List[float]) -> Optional[dict]:
    """The place that puts the middle of the ink where it is recorded."""
    shift = [(ink[i] + ink[i + 2] - built[i] - built[i + 2]) / 2 for i in (0, 1)]
    return {"at": [a + s for a, s in zip(step["params"]["at"], shift)]} if max(map(abs, shift)) > MIN_SHIFT_MM else None


def _edit(session, sketch_name: str, edits: List[dict]) -> None:
    if edits:
        session.batch([{"command": "sketch.edit", "params": {"sketch": sketch_name}}, *edits,
                       {"command": "sketch.finish", "params": {}}])


def _cap_scale(session, params: dict) -> float:
    """What the height must be multiplied by to make a capital letter as high as Fusion makes it: exactly the text height.
    SolidCraft takes the capital height from the header of the font, which can differ from the letters."""
    probe = {k: params[k] for k in ("height", "font", "bold", "italic") if k in params}
    session.checkpoint(PROBE)
    try:
        results = session.batch([{"command": "sketch.create", "params": {"plane": "XY", "name": PROBE}},
                                 {"command": "sketch.text", "params": {"text": "H", "at": [0.0, 0.0], **probe}},
                                 {"command": "sketch.finish", "params": {}}])
        box = _ink_box(session.sketch_inspect(PROBE), (results[1] or {}).get("link"))
    finally:
        session.restore(PROBE)
    scale = params["height"] / (box[3] - box[1]) if box and box[3] > box[1] else 1.0
    return scale if abs(scale - 1.0) < MAX_CAP_ERROR else 1.0


def _text_edit(sketch_name: str, link: str, change: dict) -> dict:
    return {"command": "sketch.edit_text", "params": {"sketch": sketch_name, "link": link, **change}}


def _fit_heights(session, sketch_name: str, texts: List[tuple]) -> None:
    edits = []
    for step, link, _ in texts:
        scale = _cap_scale(session, step["params"])
        if abs(scale - 1.0) > MIN_SHIFT_MM:
            edits.append(_text_edit(sketch_name, link, {"height": step["params"]["height"] * scale}))
    _edit(session, sketch_name, edits)


def _fit_boxed(session, sketch_name: str, boxed: List[tuple], make) -> None:
    inspected = session.sketch_inspect(sketch_name)
    edits = []
    for step, link, ink in boxed:
        built = _ink_box(inspected, link)
        if ink and built:
            change = make(step, ink, built)
            if change:
                edits.append(_text_edit(sketch_name, link, change))
        elif not ink and make is _place_edit:
            shift = ink_shift(inspected, link, step)
            if abs(shift) > MIN_SHIFT_MM:
                edits.append(centring_step(sketch_name, link, step, shift))
    _edit(session, sketch_name, edits)


def fit_texts(session, sketch_name: str, steps: List[dict], results: list, inks: List[Optional[List[float]]]) -> Optional[str]:
    """Give each text that the steps drew the ink of the Fusion text. `inks` has the recorded ink box in mm for each text step,
    or None: that text gets its ink centred on the middle of its text box. A text on a path gets the letter height only.
    Returns why a text differs from the Fusion text, or None."""
    drawn = [(s, r) for s, r in zip(steps, results) if s["command"] == "sketch.text"]
    texts = [(s, r["link"], ink) for (s, r), ink in zip(drawn, inks) if isinstance(r, dict) and r.get("link")]
    boxed = [text for text in texts if "path" not in text[0]["params"]]
    try:
        _fit_heights(session, sketch_name, texts)
        if any(ink for _, _, ink in boxed):
            _fit_boxed(session, sketch_name, boxed, _spacing_edit)
        if boxed:
            _fit_boxed(session, sketch_name, boxed, _place_edit)
        return _other_size(session, sketch_name, [text for text in boxed if text[2]])
    except (McpError, StepFailed) as err:
        return str(err)


def _other_size(session, sketch_name: str, texts: List[tuple]) -> Optional[str]:
    """Why a text has another size than in Fusion, such as a text of several lines: no step sets the space between lines."""
    inspected = session.sketch_inspect(sketch_name) if texts else {}
    for step, link, ink in texts:
        built = _ink_box(inspected, link)
        off = max(abs((ink[i + 2] - ink[i]) - (built[i + 2] - built[i])) for i in (0, 1)) if built else 0.0
        if off > MAX_SIZE_ERROR_MM:
            return f"the text {step['params']['text']!r} is {off:.3f} mm from its size in Fusion"
    return None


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
