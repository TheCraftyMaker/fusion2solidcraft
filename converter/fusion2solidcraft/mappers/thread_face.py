"""The diameter of a threaded face.

Fusion moves the threaded face to the thread's own diameter, also for a cosmetic thread: the major diameter of an external
thread and the minor diameter of an internal one. A cosmetic solid.thread leaves the face alone, so solid.offset_face moves it
first. SolidCraft cannot offset the point of a drill, so a bore that ends in one is drilled again with solid.hole at the new
diameter and the same depth and tip angle.
"""

from __future__ import annotations

import math
from typing import List, Optional

from ..context import FeatureContext, NotMapped
from ..units import cm_to_mm
from ..vectors import dot, norm, sub, unit

SUGGESTION = "solid.thread"
OFFSET = "solid.offset_face"
# A face this near the diameter of the thread stays where it is.
SAME_RADIUS_MM = 1e-4
SAME_MM = 0.01


def point_mm(point_cm) -> List[float]:
    return [cm_to_mm(x) for x in point_cm]


def _radial(record: dict, point: List[float]):
    """The point on the axis of the face that is level with `point`, and the vector from it to `point`."""
    low = point_mm(record["low_cm"])
    axis = unit(sub(point_mm(record["high_cm"]), low))
    height = dot(sub(point, low), axis)
    foot = [p + a * height for p, a in zip(low, axis)]
    return foot, sub(point, foot)


def _drill_point(ctx: FeatureContext, body: str, record: dict, radius: float) -> Optional[dict]:
    """position, direction, depth and tip_angle of a hole that redoes a bore with a drill point, or None for a bore
    that has none. The point is a cone on the axis that meets the bore at one end and has its apex past that end. A
    countersink meets an end too, but its apex lies inside the bore."""
    low, high = point_mm(record["low_cm"]), point_mm(record["high_cm"])
    height = norm(sub(high, low))
    axis = unit(sub(high, low))
    for found in ctx.topology(body).get("faces", []):
        cone = found.get("cone") if found.get("surface_type") == "cone" else None
        if cone is None:
            continue
        along = dot(sub(cone["apex"], low), axis)
        if norm(sub(sub(cone["apex"], low), [a * along for a in axis])) > SAME_MM:
            continue
        reach = radius / math.tan(math.radians(cone["half_angle_deg"]))
        for apex, mouth, sense in ((height + reach, low, 1.0), (-reach, high, -1.0)):
            if abs(along - apex) <= SAME_MM:
                return {"position": mouth, "direction": [round(sense * a, 9) + 0.0 for a in axis],
                        "depth": f"{round(height, 9):.9g} mm",
                        "tip_angle": f"{round(2 * cone['half_angle_deg'], 6):.9g} deg"}
    return None


def resize(ctx: FeatureContext, props: dict, faces: list) -> List[dict]:
    """The steps that give each face the diameter that Fusion gives it. Moves the point of each face reference with it."""
    thread = props["thread"]
    internal = thread.get("is_internal")
    diameter = thread.get("minor_diameter_cm" if internal else "major_diameter_cm")
    if internal is None or diameter is None:
        raise NotMapped("Fusion did not give the diameter of the threaded face", SUGGESTION)
    target = cm_to_mm(diameter) / 2
    steps = []
    for record, ref in faces:
        foot, radial = _radial(record, ref["point"])
        radius = norm(radial)
        if abs(radius - target) <= SAME_RADIUS_MM:
            continue
        name = f"{ctx.feature['name']} diameter"
        name = name if not steps else f"{name} ({len(steps) + 1})"
        tip = _drill_point(ctx, ref["body"], record, radius) if internal and target > radius else None
        if tip is not None:
            params = {"name": name, "diameter": f"{round(2 * target, 9):.9g} mm", "targets": [ref["body"]], **tip}
            steps.append({"command": "solid.hole", "params": params})
        else:
            # The normal of a bore points to its axis, so a wider bore is a negative offset.
            outward = radius - target if internal else target - radius
            params = {"name": name, "body": ref["body"], "faces": [ref["point"]],
                      "distance": f"{round(outward, 9):.9g} mm"}
            steps.append({"command": OFFSET, "params": params})
        ref["point"] = [round(f + a * target / radius, 9) for f, a in zip(foot, radial)]
    return steps
