"""User and model parameters with the owning timeline item and the role of the parameter in it."""
from .common import READ_ERRORS, iterate, short_type


def read_parameters(design):
    owners = {}
    timeline = design.timeline
    for i in range(timeline.count):
        entity = timeline.item(i).entity
        if entity is not None:
            owners[entity.entityToken] = i
    params, errors = [], []
    for p in iterate(design.allParameters):
        try:
            params.append(_read_parameter(p, owners))
        except READ_ERRORS as exc:
            # A text parameter has no numeric value. The converter has no use for it, so it is left out.
            errors.append("%s value: %s" % (getattr(p, "name", "?"), type(exc).__name__))
    record = {"parameters": params}
    if errors:
        record["read_errors"] = errors
    return record


def _read_parameter(p, owners):
    user = short_type(p) == "UserParameter"
    owner = None
    role = None
    if not user:
        created_by = p.createdBy
        owner = owners.get(created_by.entityToken) if created_by is not None else None
        role = p.role or None
    return {
        "name": p.name,
        "kind": "user" if user else "model",
        "expression": p.expression,
        "value": p.value,
        "unit": p.unit,
        "owner": owner,
        "role": role,
    }
