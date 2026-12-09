"""User and model parameters with the owning timeline item and the role of the parameter in it."""
from .common import iterate, short_type


def read_parameters(design):
    owners = {}
    timeline = design.timeline
    for i in range(timeline.count):
        entity = timeline.item(i).entity
        if entity is not None:
            owners[entity.entityToken] = i
    params = []
    for p in iterate(design.allParameters):
        user = short_type(p) == "UserParameter"
        owner = None
        role = None
        if not user:
            created_by = p.createdBy
            owner = owners.get(created_by.entityToken) if created_by is not None else None
            role = p.role or None
        params.append({
            "name": p.name,
            "kind": "user" if user else "model",
            "expression": p.expression,
            "value": p.value,
            "unit": p.unit,
            "owner": owner,
            "role": role,
        })
    return {"parameters": params}
