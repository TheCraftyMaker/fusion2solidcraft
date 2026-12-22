"""A bundle from an add-in that did not record patterns and mirrors has an empty properties record for them. It must load,
and the item falls back."""
import pytest

from fusion2solidcraft.bundle import _load_schema, validate
from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import mapper_for
from pattern_support import context

TYPES = ["RectangularPattern", "CircularPattern", "PathPattern", "Mirror"]


@pytest.mark.parametrize("kind", TYPES)
def test_empty_record_matches_the_schema(kind):
    record = {"index": 3, "name": "Mirror2", "type": kind, "properties": {}, "picks": []}
    assert validate(record, _load_schema("feature")) == []


@pytest.mark.parametrize("kind", TYPES)
def test_empty_record_falls_back_with_the_reason(make_bundle, kind):
    ctx = context(make_bundle, {"index": 1, "name": "Mirror2", "type": kind, "properties": {}, "picks": []})
    with pytest.raises(NotMapped, match="export the design again"):
        mapper_for(kind)(ctx)
