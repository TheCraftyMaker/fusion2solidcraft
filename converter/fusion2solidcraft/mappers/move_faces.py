"""The Move of faces: one solid.transform_face for each picked face, with the transform of the move.

The transform is the record of features/move.py: 16 numbers, row major, the translation in cm in elements 3, 7 and 11.
It turns about the world origin and then translates, which is also the order of solid.transform_face.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence

from ..context import FeatureContext
from ..picks import resolve_face
from ..units import cm_to_mm
from ..vectors import dot, norm, unit

IDENTITY = [1, 0, 0, 0, 1, 0, 0, 0, 1]


def translation_mm(m: Sequence[float]) -> List[float]:
    return [cm_to_mm(m[3]), cm_to_mm(m[7]), cm_to_mm(m[11])]


def is_turn(m: Sequence[float]) -> bool:
    return any(abs(a - b) >= 1e-12 for a, b in zip([*m[0:3], *m[4:7], *m[8:11]], IDENTITY))


def _axis_angle(m: Sequence[float]):
    """(unit axis, angle in radians) of the rotation part of the transform."""
    r = [list(m[0:3]), list(m[4:7]), list(m[8:11])]
    skew = [r[2][1] - r[1][2], r[0][2] - r[2][0], r[1][0] - r[0][1]]
    cos = max(-1.0, min(1.0, (r[0][0] + r[1][1] + r[2][2] - 1.0) / 2.0))
    angle = math.atan2(norm(skew) / 2.0, cos)
    if cos > -0.9:
        return unit(skew), angle
    # Near a half turn the skew part vanishes, so the axis comes from the symmetric part.
    i = max(range(3), key=lambda k: r[k][k])
    lead = math.sqrt((r[i][i] - cos) / (1.0 - cos))
    axis = [lead if j == i else (r[i][j] + r[j][i]) / (2.0 * (1.0 - cos) * lead) for j in range(3)]
    if dot(axis, skew) < 0:
        axis = [-a for a in axis]
    return unit(axis), angle


def face_steps(ctx: FeatureContext, picks: List[dict], m: Sequence[float]) -> List[dict]:
    """The faces move one at a time. In a plain translation the face that leads goes first, so that it makes room for
    the faces behind it."""
    shift = translation_mm(m)
    motion: Dict[str, object] = {"translate": shift}
    faces = [(resolve_face(ctx, p), ctx.bodies.sc_name(p["body_token"])) for p in picks]
    if is_turn(m):
        axis, angle = _axis_angle(m)
        motion.update(axis=[round(a, 9) + 0.0 for a in axis], origin=[0, 0, 0], angle=f"{math.degrees(angle):.12g} deg")
    else:
        faces.sort(key=lambda face: -dot(face[0], shift))
    name = ctx.feature["name"]
    return [{"command": "solid.transform_face",
             "params": {"name": name if not n else f"{name} ({n + 1})", "body": body, "face": point, **motion}}
            for n, (point, body) in enumerate(faces)]
