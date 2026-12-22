"""A cut or join of a body's own faces that SolidCraft refuses: the same faces moved with solid.offset_face.

SolidCraft can leave the edges of a cut face apart at a corner by less than its tolerance. It then refuses the next cut of
that face, but it can still move the face. Between walls at right angles to the face, the two give the same body. The check
against Fusion's result decides, so an offset with another shape falls back.
"""

from __future__ import annotations

from typing import List, Optional

from .context import FeatureContext
from .cut_overshoot import distance_value
from .feature_steps import FeatureFailed
from .report import FEATURE_NOT_SUPPORTED

# The fields of an extrude that only moves faces of one body by a distance.
PLAIN_FIELDS = {"name", "faces", "operation", "targets", "distance"}
# A cut goes into the body and a join goes out of it, along the normal of the face.
SIGNS = {"cut": -1, "join": 1}


def offset_steps(ctx: FeatureContext, steps: List[dict], failed: FeatureFailed) -> Optional[List[dict]]:
    """The extrude as one solid.offset_face, or None when it is not a plain extrude of faces of its only target, or Fusion
    recorded no result to check the offset against."""
    if failed.code != FEATURE_NOT_SUPPORTED or len(steps) != 1 or steps[0]["command"] != "solid.extrude":
        return None
    params = steps[0]["params"]
    if set(params) != PLAIN_FIELDS or len(params["targets"]) != 1:
        return None
    if ctx.bundle.result(ctx.index) is None or ctx.bundle.result_step(ctx.index) is None:
        return None
    if distance_value(ctx) * SIGNS.get(params["operation"], 0) <= 0:
        return None
    owners = {p.get("body_token") for p in ctx.feature["picks"] if p.get("role") == "profile"}
    body = params["targets"][0]
    if any(not ctx.bodies.has(t) or ctx.bodies.sc_name(t) != body for t in owners):
        return None
    return [{"command": "solid.offset_face", "params": {"name": params["name"], "body": body, "faces": params["faces"],
                                                        "distance": params["distance"]}}]


def offset_note(failed: FeatureFailed) -> str:
    return f"built with solid.offset_face, because the extrude failed: {failed.message}"
