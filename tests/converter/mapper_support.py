"""What a mapper test needs around a mapper: the context that a mapper gets, its steps and the feature schema."""

from fusion2solidcraft.bundle import _load_schema, validate
from fusion2solidcraft.context import BodyMap, FeatureContext
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.params import ParamMap
from scfakes import FakeSession


def feature_context(bundle, index, params=(), **fields):
    """The FeatureContext of feature `index` of `bundle`. `params` is a list of parameter records. The other fields of
    the context are keywords. `bodies` is an empty BodyMap and `session` is a FakeSession unless given."""
    fields.setdefault("bodies", BodyMap())
    fields.setdefault("session", FakeSession())
    return FeatureContext(bundle=bundle, index=index, feature=bundle.feature(index), params=ParamMap(list(params)),
                          **fields)


def steps_of(ctx, key, commands):
    """The params of the steps that the mapper `key` returns. Fails unless their commands are `commands`."""
    steps = MAPPERS[key](ctx)
    assert [s["command"] for s in steps] == commands
    return [s["params"] for s in steps]


def against(value, name):
    """Errors of value against one definition of the feature schema."""
    schema = _load_schema("feature")
    return validate(value, {"$ref": "#/definitions/" + name, "definitions": schema["definitions"]})
