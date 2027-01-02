"""Finds the SolidCraft ids of the curves whose id a step does not tell beforehand (the copies of a pattern or an offset) by their
place in the built sketch, and adds the constraints on them in a second batch."""

from __future__ import annotations

import logging
import math
from typing import Collection, Dict, List, Optional, Tuple

from .curve_match import curve_ends
from .mcp_client import McpError, McpServerExited, McpTimeout
from .report import SKETCH_CONSTRAINT_DROPPED
from .session import StepFailed
from .sketch_geometry import norm_type, xy
from .sketch_state import SketchSteps

log = logging.getLogger(__name__)
TOL_MM = 1e-3
LATE_GUARD = "sketch-late-guard"


def _near(a, b) -> bool:
    return math.dist(a, b) <= TOL_MM


def _built_ends(seen: dict) -> List[Tuple[str, List[float]]]:
    """The end points of a curve in the reply of sketch.inspect: their ids and places."""
    if "start_at" in seen and "end_at" in seen:
        return [(seen["start"], seen["start_at"]), (seen["end"], seen["end_at"])]
    if seen.get("points_at"):
        return [(seen["points"][n], seen["points_at"][n]) for n in (0, -1)]
    return []


def _same_line(g: dict, seen: dict) -> bool:
    a, b = xy(g["start"]), xy(g["end"])
    return any(_near(a, p) and _near(b, q) for p, q in ((seen["start_at"], seen["end_at"]), (seen["end_at"], seen["start_at"])))


def _same_arc(g: dict, seen: dict) -> bool:
    """SolidCraft reports each arc counterclockwise."""
    a, b = xy(g["start"]), xy(g["end"])
    if (g.get("normal") or [0, 0, 1])[2] < 0:
        a, b = b, a
    return _near(xy(g["center"]), seen["center_at"]) and _near(a, seen["start_at"]) and _near(b, seen["end_at"])


def _same_circle(g: dict, seen: dict) -> bool:
    return _near(xy(g["center"]), seen["center_at"]) and abs(10 * g["radius"] - seen["radius"]) <= TOL_MM


def _same_ellipse(g: dict, seen: dict) -> bool:
    centre, axis = xy(g["center"]), g["major_axis"]
    reach = 10 * g["major_radius"] / math.hypot(axis[0], axis[1])
    ends = [[c + sign * reach * a for c, a in zip(centre, axis)] for sign in (1, -1)]
    return (_near(centre, seen["center_at"]) and abs(10 * g["minor_radius"] - seen["minor_radius"]) <= TOL_MM
            and any(_near(end, seen["major_at"]) for end in ends))


def _same_spline(g: dict, seen: dict) -> bool:
    mine, built = [xy(p) for p in g.get("control_points") or []], seen.get("points_at") or []
    return bool(mine) and len(mine) == len(built) and any(all(map(_near, mine, order)) for order in (built, built[::-1]))


_SAME = {"line": _same_line, "arc": _same_arc, "circle": _same_circle, "ellipse": _same_ellipse}


def can_find(curve: dict) -> bool:
    """True for a curve that `find_curves` can compare with the curves of a built sketch."""
    g = curve["geometry"]
    return norm_type(curve["type"]) in _SAME or bool(g.get("control_points")) and "rho" not in g


def _same(curve: dict, seen: dict) -> bool:
    kind = norm_type(curve["type"])
    if kind in _SAME or seen.get("type") in _SAME:
        return seen.get("type") == kind and _SAME[kind](curve["geometry"], seen)
    return seen.get("type") == "spline" and _same_spline(curve["geometry"], seen)


def find_curves(inspected: dict, curves: Dict[str, dict], wanted: Collection[str], taken: Collection[str]) -> Dict[str, dict]:
    """The built curve of each wanted Fusion curve id, from the reply of sketch.inspect. `taken` holds the SolidCraft ids that
    other curves have. A curve that no built curve or more than one matches is left out."""
    free = [seen for seen in inspected.get("curves", []) if seen["id"] not in taken and not seen.get("link")]
    found = {}
    for cid in wanted:
        fits = [seen for seen in free if _same(curves[cid], seen)]
        if len(fits) == 1:
            found[cid] = fits[0]
    return found


def find_waiting(session, sketch_name: str, ids, curves: Dict[str, dict]) -> None:
    """Give `ids`, the SketchIds of the build, the curves that wait for their id in the built sketch."""
    if ids.pending:
        for cid, seen in find_curves(session.sketch_inspect(sketch_name), curves, sorted(ids.pending), ids.taken()).items():
            ids.found(cid, seen["id"], point_names(curves[cid], seen))


def point_names(curve: dict, seen: dict) -> Dict[str, str]:
    """The SolidCraft point ids of the ends and centre of a found curve, by the suffix that the record uses."""
    names = {"center": seen["center"]} if seen.get("center") else {}
    ends: Optional[List[list]] = curve_ends(curve)
    for tail, end in zip(("start", "end"), ends or []):
        name = next((pid for pid, at in _built_ends(seen) if _near(xy(end), at)), None)
        if name:
            names[tail] = name
    return names


def moved(before: dict, after: dict) -> bool:
    """True when a point of the sketch has another place in the second reply of sketch.inspect."""
    places = {p["id"]: p["at"] for p in after.get("points", [])}
    return any(p["id"] in places and not _near(p["at"], places[p["id"]]) for p in before.get("points", []))


def map_late(mapper, item) -> SketchSteps:
    """The constraints and dimensions of a timeline item on the curves that show only in the built sketch, and their losses."""
    out = SketchSteps(item.index)
    try:
        mapper.map_late(out)
    except Exception as err:  # pylint: disable=broad-exception-caught
        # The mapper broke on data it did not expect. The built sketch stays, and the traceback goes to the log.
        log.exception("timeline item %d (%s): the second batch failed", item.index, item.name)
        out.loss(SKETCH_CONSTRAINT_DROPPED, f"the constraints on pattern and offset copies are left out: {type(err).__name__}: {err}")
    return out


def add_late(session, sketch_name: str, steps: List[dict], refusals) -> Optional[float]:
    """Add constraint and dimension steps to a built sketch, and return its degrees of freedom. A step that SolidCraft refuses
    becomes a loss in `refusals`. The sketch goes back to what it was when the steps move a point of it."""
    left = list(steps)
    dof = why = None
    session.checkpoint(LATE_GUARD)
    try:
        before = session.sketch_inspect(sketch_name)
        dof = before.get("dof")
        _run_late(session, sketch_name, left, refusals)
        after = session.sketch_inspect(sketch_name)
        if moved(before, after):
            why = "it moves the sketch"
        else:
            dof = after.get("dof")
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        why = str(err)
    if why is None:
        session.forget(LATE_GUARD)
        return dof
    session.restore(LATE_GUARD)
    for step in left:
        refusals.lose(step, why)
    return dof


def _run_late(session, sketch_name: str, left: List[dict], refusals) -> None:
    """Run the steps in `left` as one batch. A refused step leaves `left`, or a weaker step takes its place."""
    while left:
        try:
            session.batch([{"command": "sketch.edit", "params": {"sketch": sketch_name}}, *left,
                           {"command": "sketch.finish", "params": {}}])
            return
        except StepFailed as err:
            at = err.step - 1
            if not 0 <= at < len(left) or refusals.full():
                for step in left:
                    refusals.lose(step, err.message)
                left.clear()
                return
            instead = refusals.replacement(left[at], err)
            left[at:at + 1] = [instead] if instead else []
