"""The two checks that the Hole mapper tests share."""
import pytest

from fusion2solidcraft.context import NotMapped
from hole_support import context, mapped


def one(make_bundle, feature, **fields):
    steps = mapped(context(make_bundle, feature, **fields))
    assert len(steps) == 1
    return steps[0]


def refused(make_bundle, feature, match):
    with pytest.raises(NotMapped, match=match):
        mapped(context(make_bundle, feature))
