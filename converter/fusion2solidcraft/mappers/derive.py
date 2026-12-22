"""Derive to a STEP import of the source design's final geometry, with the loss `fusion/derive.base-body`.

DeriveFeature.bodies is empty in the API, so the record lists the derived bodies by component and name. The bodies are
imported in that order and take those names, or `<name> (2)` and so on where SolidCraft refuses a name.
The API gives no transform, so a null transform means the identity; a recorded transform moves the bodies with
solid.move. The import runs in the mapper, because the STEP file must be in the session's folder. The fallback of a Derive
uses import_derived too. A Derive item has no results/<index>.json, so it has no feature check.
"""

from __future__ import annotations

import re
from typing import List

from ..context import FeatureContext, NotMapped
from ..report import DERIVE_BASE_BODY, Loss
from ..session import ImportRefused
from ..units import cm_to_mm

SUGGESTION = "file.insert_step"
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


_STEP_SOLID = re.compile(rb"(?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\s*\(\s*'((?:[^']|'')*)'")


def step_body_names(data: bytes) -> List[str]:
    """The names of the solids in a STEP file, in file order. SolidCraft's reader numbers its bodies the same way."""
    return [m.group(1).decode("latin-1").replace("''", "'") for m in _STEP_SOLID.finditer(data)]


def _pick_body(found: List[str], wanted: str) -> int:
    """The index of the one STEP body that is the derived body `wanted`, by its name in the STEP file."""
    where = [i for i, name in enumerate(found) if name == wanted]
    if len(where) == 1:
        return where[0]
    detail = f"{len(where)} of them are named {wanted!r}" if where else f"no body named {wanted!r}"
    raise ValueError(f"the STEP data holds {len(found)} bodies but 1 names were given, and {detail}")


def import_derived(ctx: FeatureContext) -> List[dict]:
    """Import the source's final geometry into the root component under the recorded names, bind the tokens and record
    the base-body loss. Returns the steps that move the bodies to the Fusion transform (none for the identity)."""
    props = ctx.feature.get("properties", {})
    bodies = props.get("bodies") or []
    source = props.get("source") or {}
    if not bodies:
        raise NotMapped("the record lists no derived bodies", SUGGESTION)
    try:
        data = ctx.bundle.derived_step(source["design_id"])
    except KeyError as err:
        raise NotMapped(f"the bundle has no STEP of the derive source: {err}", SUGGESTION) from err
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in bodies]
    try:
        final = _import_bodies(ctx, data, bodies, names)
    except (ValueError, ImportRefused) as err:
        for b in bodies:
            ctx.bodies.drop(b["token"])
        raise NotMapped(f"the derive source could not be imported as the recorded bodies: {err}",
                        SUGGESTION) from err
    for b, wanted, name in zip(bodies, names, final):
        if name != wanted:
            ctx.bodies.assign(b["token"], name, b["name"], b.get("component"))
            ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature.get('name')}): the derived body "
                                f"{b['name']!r} is named {name!r} in SolidCraft, because SolidCraft refused the "
                                f"name {wanted!r}")
    label = source.get("name") or source["design_id"]
    ctx.losses.append(Loss(DERIVE_BASE_BODY, ctx.index,
                           f"the bodies derived from {label} are imported without their history",
                           "Link the source design in SolidCraft if its history is needed."))
    transform = props.get("transform")
    if transform is None or all(abs(a - b) < 1e-9 for a, b in zip(transform, IDENTITY)):
        return []
    matrix = list(transform)
    for i in (3, 7, 11):
        matrix[i] = cm_to_mm(matrix[i])
    return [{"command": "solid.move", "params": {"bodies": final, "matrix": matrix, "name": ctx.feature["name"]}}]


def _import_bodies(ctx: FeatureContext, data: bytes, bodies: List[dict], names: List[str]) -> List[str]:
    """Import the whole STEP, or, when one body is derived out of a larger STEP, only that body."""
    found = step_body_names(data)
    index = _pick_body(found, bodies[0]["name"]) if len(bodies) == 1 and len(found) > 1 else None
    return ctx.session.import_step(data, names, feature_name=ctx.feature.get("name"), body_index=index)


def map_derive(ctx: FeatureContext) -> List[dict]:
    if ctx.feature.get("properties", {}).get("is_place_objects_at_origin"):
        raise NotMapped("Fusion placed the derived objects at the origin, and the bundle records no offset for that",
                        SUGGESTION)
    return import_derived(ctx)


def register(mappers: dict) -> None:
    mappers["Derive"] = map_derive
