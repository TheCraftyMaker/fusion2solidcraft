"""A model parameter with its role, so the converter can find the parameter of a feature field."""
from ..feature_reading import expr


def with_role(parameter):
    return dict(expr(parameter), role=getattr(parameter, "role", None))
