"""What the pattern and mirror mappers share: the entities that they copy, the names of the new bodies, and the
expressions of counts, lengths and angles. A module without register(mappers) is a helper, so it is not registered."""

from __future__ import annotations

from typing import Dict, List, NamedTuple, Optional, Sequence

from ..body_map import free_name
from ..context import FeatureContext, NotMapped, ensure_named
from ..picks import resolve_body
from ..units import cm_to_mm, rad_to_deg

ENTITY_TYPES = ("Features", "Bodies")


class Inputs(NamedTuple):
    """What the item copies: the SolidCraft `params` that name it (`features` or `bodies`) and its number of bodies."""

    params: Dict[str, object]
    bodies: int


def props(ctx: FeatureContext) -> dict:
    return ctx.feature.get("properties", {})


def input_params(ctx: FeatureContext, suggestion: str) -> Inputs:
    """`features` (SolidCraft feature ids as text) or `bodies` (SolidCraft body names) for the entities that the item copies,
    and the number of input bodies. Raises NotMapped for an input that SolidCraft cannot copy."""
    p = props(ctx)
    if "entity_type" not in p:
        raise NotMapped("the bundle records nothing of this feature, because the add-in that wrote it did not read this "
                        "type: export the design again", suggestion)
    ensure_named("entity type", p.get("entity_type"), suggestion)
    ensure_named("compute option", p.get("compute_option"), suggestion)
    entity = p.get("entity_type")
    if entity == "Faces":
        raise NotMapped("SolidCraft has no pattern or mirror of faces", suggestion)
    if entity == "Occurrences":
        raise NotMapped("a pattern or mirror of occurrences has no mapping yet", suggestion)
    if entity == "ConstructionGeometry":
        raise NotMapped("a pattern or mirror of construction geometry has no mapping", suggestion)
    if entity not in ENTITY_TYPES:
        raise NotMapped("the feature records no known entity type to copy", suggestion)
    picks = [pick for pick in ctx.feature.get("picks", []) if pick.get("role") == "inputs"]
    kind = "feature" if entity == "Features" else "body"
    if not picks or any(pick.get("kind") != kind for pick in picks):
        raise NotMapped(f"the feature copies {entity.lower()}, but its input picks are not all {kind}s", suggestion)
    if entity == "Bodies":
        names: List[str] = []
        for pick in picks:
            name = resolve_body(ctx, pick)
            if name not in names:
                names.append(name)
        return Inputs({"bodies": names}, len(names))
    return Inputs({"features": _feature_ids(ctx, picks, suggestion)}, 0)


def _feature_ids(ctx: FeatureContext, picks: List[dict], suggestion: str) -> List[str]:
    ids: List[str] = []
    for pick in picks:
        built = ctx.built.get(pick.get("index"))
        if not built:
            raise NotMapped(f"the input feature {pick.get('name')} did not convert, so SolidCraft has no feature to copy",
                            suggestion)
        ids.extend(str(i) for i in built if str(i) not in ids)
    return ids


def new_body_names(ctx: FeatureContext, copies: int) -> Dict[str, List[str]]:
    """`body_names` for the bodies that the item makes, in the order of Fusion's result, when their number is the number
    of copies that was expected. The new names are bound to the Fusion tokens. A suppressed item has no result."""
    if ctx.suppressed or copies <= 0:
        return {}
    created = [b for b in ctx.result_bodies() if not ctx.bodies.has(b["token"])]
    if len(created) != copies:
        return {}
    return {"body_names": [ctx.bodies.bind(b["token"], b["name"], b.get("component")) for b in created]}


def role_of(ctx: FeatureContext, record: Optional[dict]) -> Optional[str]:
    """The role of the model parameter that has the name in this {expression, value, name} record."""
    name = (record or {}).get("name")
    for p in ctx.bundle.parameters():
        if p.get("kind") != "user" and p.get("owner") == ctx.index and p.get("name") == name and p.get("role"):
            return p["role"]
    return None


def _parameter_text(ctx: FeatureContext, record: Optional[dict]) -> Optional[str]:
    role = role_of(ctx, record)
    return ctx.params.expr_for(ctx.index, role) if role else None


def value_mm(record: Optional[dict], what: str) -> float:
    if not record or record.get("value") is None:
        raise NotMapped(f"the feature records no {what}")
    return cm_to_mm(record["value"])


def instance_count(record: Optional[dict], elements: Sequence[dict]) -> int:
    """The quantity of a pattern in one row. Fusion counts the original, and gives one element for each instance."""
    if not record or record.get("value") is None:
        raise NotMapped("the pattern records no quantity")
    count = int(round(record["value"]))
    if count != len(elements):
        raise NotMapped(f"the pattern has quantity {count} but {len(elements)} elements")
    return count


def _positive(text: str, record: dict) -> str:
    """The expression with the sign that makes it positive. The mapper turns the direction or the axis instead."""
    return f"-({text})" if record["value"] < 0 else text


def length_text(ctx: FeatureContext, record: Optional[dict], what: str) -> str:
    """The length of a pattern as a positive length."""
    value_mm(record, what)
    return _positive(ctx.length(role_of(ctx, record), record), record)


def count_text(ctx: FeatureContext, record: Optional[dict], instances: int) -> str:
    """The count of a pattern: the expression of its quantity when the instances are that many, else their number."""
    text = _parameter_text(ctx, record)
    if text and record.get("value") is not None and int(round(record["value"])) == instances:
        return text
    return str(instances)


def angle_text(ctx: FeatureContext, record: dict) -> str:
    """The angle of a pattern as a positive angle: the expression of its parameter, else the value in degrees."""
    return _positive(_parameter_text(ctx, record) or f"{rad_to_deg(record['value']):g} deg", record)


def elements_of(p: dict) -> List[dict]:
    elements = p.get("elements")
    if not isinstance(elements, list) or not elements:
        raise NotMapped("the pattern records no elements, so its instances are not known")
    return elements


def skipped_instances(elements: List[dict], instances: Sequence[int], centered: bool) -> List[int]:
    """The numbers of the instances whose elements are suppressed (1 is the original)."""
    skipped = sorted({n for e, n in zip(elements, instances) if e.get("suppressed")})
    if centered and skipped:
        raise NotMapped("SolidCraft cannot skip an instance of a pattern with the original in the centre")
    if 1 in skipped:
        raise NotMapped("the original instance is suppressed, and SolidCraft always keeps it")
    return skipped


def layered_steps(ctx: FeatureContext, command: str, copied: Inputs, options: dict, instances: int, layers: int) -> List[dict]:
    """The steps of a pattern of bodies whose row of `instances` lies `layers` times in the same place: the row, then a copy
    in place of the whole row for each further layer, because SolidCraft refuses a pattern with a spacing of zero. The
    copies name the bodies of the row, so bodies without a name from Fusion's result get a free one."""
    bodies = copied.params["bodies"]
    new = copied.bodies * (instances * layers - 1)
    names = new_body_names(ctx, new).get("body_names")
    if names is None:
        taken = set(ctx.session.body_names())
        names = [free_name(taken, bodies[k % len(bodies)]) for k in range(new)]
    size = copied.bodies * instances
    row, rest = names[:size - copied.bodies], names[size - copied.bodies:]
    name = ctx.feature["name"]
    steps = [{"command": command, "params": {"name": name, **copied.params, **options, "body_names": row}}]
    for layer in range(1, layers):
        steps.append({"command": "solid.move", "params": {
            "name": f"{name} ({layer + 1})", "bodies": bodies + row, "copy": True,
            "body_names": rest[(layer - 1) * size:layer * size]}})
    return steps


def step(ctx: FeatureContext, command: str, copied: Inputs, options: dict, total: int) -> List[dict]:
    """The one step of an item. `options` may hold `skip`. With nothing skipped, the new bodies of a pattern of `total`
    instances are named, as are the bodies that a mirror makes (total 2)."""
    params: Dict[str, object] = {"name": ctx.feature["name"]}
    params.update(copied.params)
    params.update(options)
    if "skip" not in options and "combine" not in options and copied.bodies:
        params.update(new_body_names(ctx, copied.bodies * (total - 1)))
    return [{"command": command, "params": params}]
