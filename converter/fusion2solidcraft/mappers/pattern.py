"""Rectangular Pattern, Circular Pattern, Pattern on Path and Mirror, as solid.pattern.* and solid.mirror (design:
docs/patterns-mirror.md). This module has Mirror and the register function. The three patterns are in pattern_rect.py,
pattern_circ.py and pattern_path.py, and what they share is in pattern_input.py and pattern_layout.py.

The add-in records the entities that the item copies, its options and one element for each instance with its transform.
A rectangular pattern is proved before it goes to SolidCraft: the positions of the elements give the count, the step, the
side and the alignment, and the options go out only when they give those positions again. The step check compares the
surfaces of each pattern and mirror with Fusion's result. A suppressed element becomes a skipped instance. Features are
copied by the SolidCraft feature ids of the items that built them. The bodies that Fusion made are named in `body_names`
only when nothing is skipped. A record that the add-in could not read makes the feature fall back
(ensure_complete), as does an option that SolidCraft has not.
"""

from __future__ import annotations

from typing import Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete
from ..picks import resolve_face
from ..units import point_mm
from ..vectors import norm, unit
from .pattern_circ import map_circular
from .pattern_input import input_params, props, step
from .pattern_layout import clean
from .pattern_path import map_path
from .pattern_rect import map_rectangular

COMMAND = "solid.mirror"
PLANES = ("XY", "XZ", "YZ")


def _plane(ctx: FeatureContext, p: dict):
    """The plane of the mirror: an origin plane by name, a face by its point, else a plane of origin and normal."""
    pick = next((q for q in ctx.feature.get("picks", []) if q.get("role") == "plane"), None)
    if pick is not None and pick.get("kind") == "face":
        return {"face": resolve_face(ctx, pick)}
    if pick is not None and pick.get("kind") == "plane":
        name = (pick.get("name") or "").strip().upper()
        name = name[: -len(" PLANE")] if name.endswith(" PLANE") else name
        if name in PLANES:
            return name
    geometry = p.get("plane_geometry")
    valid = isinstance(geometry, dict) and norm(geometry.get("normal") or []) and len(geometry.get("origin_cm") or []) == 3
    if pick is None or not valid:
        raise NotMapped("the mirror plane is not an origin plane or a face, and the add-in recorded no geometry for it", COMMAND)
    return {"origin": [clean(x) for x in point_mm(geometry["origin_cm"])], "normal": [clean(x) for x in unit(geometry["normal"])]}


def map_mirror(ctx: FeatureContext) -> List[dict]:
    ensure_complete(ctx, "mirror")
    p = props(ctx)
    copied = input_params(ctx, COMMAND)
    options: Dict[str, object] = {"plane": _plane(ctx, p)}
    if p.get("is_combine"):
        options["combine"] = True
    return step(ctx, COMMAND, copied, options, 2)


def register(mappers: dict) -> None:
    mappers["RectangularPattern"] = map_rectangular
    mappers["CircularPattern"] = map_circular
    mappers["PathPattern"] = map_path
    mappers["Mirror"] = map_mirror
