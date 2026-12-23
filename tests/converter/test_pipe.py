"""Pipe to solid.pipe."""
import pytest

from fusion2solidcraft.context import BodyMap, NotMapped
from mapper_support import against, steps_of
from primitive_support import context
from scbundles import model_param, user_param
from scshapes import Box, box_cm

RESULT = [box_cm("t9", "Body1", Box(0, 0, 0, 10, 10, 50))]
CURVE = {"kind": "sketch_curve", "sketch_index": 0, "curve_id": "a0", "point": [0, 0, 0], "role": "path", "opposed": False}
REFS = {0: (7, {"a0": "c9", "a1": "c10"})}


def length(text, value):
    return {"expression": text, "value": value}


def pipe_props(**over):
    props = {"operation": "NewBody", "path": [CURVE], "path_closed": False, "distance_one": length("1", 1.0),
             "distance_two": None, "section_type": "Circular", "section_size": length("10 mm", 1.0), "is_hollow": False,
             "section_thickness": None}
    props.update(over)
    return props


def pipe(make_bundle, params=(), **over):
    return context(make_bundle, "Pipe", result=RESULT, props=pipe_props(**over), params=params, sketch_refs=dict(REFS))


def test_record_matches_the_schema():
    assert against(pipe_props(), "pipe_properties") == []
    assert against(pipe_props(section_type="Round"), "pipe_properties") != []


def test_a_solid_pipe_along_sketch_curves(make_bundle):
    second = dict(CURVE, curve_id="a1")
    [p] = steps_of(pipe(make_bundle, path=[CURVE, second]), "Pipe", ["solid.pipe"])
    assert p == {"name": "Pipe1", "path_sketch": 7, "path": ["c9", "c10"], "diameter": "10 mm", "operation": "new",
                 "body_name": "Body1"}


def test_a_hollow_pipe_has_a_wall_that_follows_a_parameter(make_bundle):
    params = [user_param("wall", "1 mm", 0.1, "mm"), model_param("d2", "wall", 0.1, "mm", (1, "SectionThickness"))]
    ctx = pipe(make_bundle, params=params, is_hollow=True, section_thickness=length("wall", 0.1))
    assert steps_of(ctx, "Pipe", ["solid.pipe"])[0]["wall"] == "wall"


def test_a_cut_without_participants_takes_every_touched_body(make_bundle):
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    ctx = context(make_bundle, "Pipe", result=[box_cm("t1", "Plate", Box(0, 0, 0, 10, 10, 10))],
                  props=pipe_props(operation="Cut"), sketch_refs=REFS, bodies=bodies)
    assert steps_of(ctx, "Pipe", ["solid.pipe"])[0]["all_bodies_touched"] is True


@pytest.mark.parametrize("change, word", [
    ({"section_type": "Square"}, "section"),
    ({"section_type": 7}, "section type"),
    ({"operation": "NewComponent"}, "operation"),
    ({"distance_one": {"expression": "0.5", "value": 0.5}}, "path"),
    ({"path": []}, "path"),
    ({"path": [CURVE, dict(CURVE, sketch_index=2)]}, "path"),
])
def test_options_with_no_mapping_fall_back(make_bundle, change, word):
    ctx = pipe(make_bundle, **change)
    ctx.sketch_refs[2] = (8, {"a0": "c1"})
    with pytest.raises(NotMapped) as err:
        steps_of(ctx, "Pipe", [])
    assert word in err.value.reason


def test_a_record_of_an_old_add_in_falls_back(make_bundle):
    ctx = context(make_bundle, "Pipe", result=RESULT, props={})
    with pytest.raises(NotMapped):
        steps_of(ctx, "Pipe", [])
