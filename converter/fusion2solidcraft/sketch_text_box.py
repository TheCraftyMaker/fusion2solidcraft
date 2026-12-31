"""The box of a sketch text: its lines, its middle, and the side of the sketch that the text faces."""

from __future__ import annotations

import math
from typing import List, Optional

from .sketch_geometry import norm_type

TOL_CM = 1e-4


def is_text(curve: dict) -> bool:
    return norm_type(curve["type"]) == "text"


def _box_lines(sketch: dict, curve: dict) -> List[dict]:
    """The geometry of the lines of the text box in the order of the box. In a record without a layout, they are the
    construction lines along and square to the text."""
    layout = curve["geometry"].get("layout")
    if layout is None:
        return _lines_along(sketch, curve["geometry"].get("angle"))
    by_id = {c["id"]: c["geometry"] for c in sketch["curves"]}
    return [by_id[cid] for cid in layout.get("box") or [] if cid in by_id]


def faces_back(sketch: dict, curve: dict) -> bool:
    """True when the text faces the back of the sketch, so Fusion extrudes it against the sketch normal."""
    lines = _box_lines(sketch, curve)
    if len(lines) != 4:
        return False
    (ax, ay), (bx, by) = ([g["end"][i] - g["start"][i] for i in (0, 1)] for g in lines[:2])
    return ax * by - ay * bx < 0


def _lines_along(sketch: dict, angle: Optional[float]) -> List[dict]:
    """The geometry of the construction lines that are along or square to the direction at this angle."""
    if angle is None:
        return []
    direction = math.cos(angle), math.sin(angle)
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
            lines.append(g)
    return lines


def _box_corners(sketch: dict, angle: float) -> Optional[List[List[float]]]:
    """The four corners of the construction rectangle whose sides are along and square to the text direction, or None
    when the sketch has no such rectangle of four lines."""
    lines = [(g["start"][:2], g["end"][:2]) for g in _lines_along(sketch, angle)]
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
    corners = _box_corners(sketch, curve["geometry"]["angle"])
    if corners is None:
        return None
    return [sum(c[0] for c in corners) / 4, sum(c[1] for c in corners) / 4]
