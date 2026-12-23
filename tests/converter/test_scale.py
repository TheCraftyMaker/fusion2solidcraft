"""The Scale mapper."""
import pytest

from face_tools_support import context, scale_record
from fusion2solidcraft.context import NotMapped
from mapper_support import against, steps_of


def test_record_matches_the_schema():
    assert against(scale_record()["properties"], "scale_properties") == []


def test_uniform_scale(make_bundle):
    ctx = context(make_bundle, scale_record(), shape="S", fusion="S")
    [params] = steps_of(ctx, "Scale", ["solid.scale"])
    assert params == {"name": "Scale1", "bodies": ["Body1"], "origin": [10, 0, 0], "factor": 2.0}


def test_non_uniform_scale_keeps_the_parameter_names(make_bundle):
    record = scale_record(is_uniform=False, factor=None,
                          factors=[{"expression": "sx", "value": 2.0, "role": "XScale"},
                                   {"expression": "1", "value": 1.0, "role": "YScale"},
                                   {"expression": "3", "value": 3.0, "role": "ZScale"}])
    [params] = steps_of(context(make_bundle, record), "Scale", ["solid.scale"])
    assert params["factors"] == ["sx", 1.0, 3.0]
    assert "factor" not in params


def test_scale_of_a_sketch_falls_back(make_bundle):
    record = scale_record(unreadable_picks=["Sketch"])
    with pytest.raises(NotMapped, match="Sketch"):
        steps_of(context(make_bundle, record), "Scale", [])


def test_scale_without_a_point_falls_back(make_bundle):
    with pytest.raises(NotMapped, match="point"):
        steps_of(context(make_bundle, scale_record(origin_cm=None)), "Scale", [])
