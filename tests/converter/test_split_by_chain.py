"""Split Body with a sketch curve that other curves join: Fusion cuts along the whole chain."""

import pytest

from fusion2solidcraft.context import NotMapped
from body_ops_support import body_pick, bodymap, context, one_step, split
from sketch_records import curve
from test_split_by_sketch_tool import curve_tool, line_sketch

U_REFS = {0: (7, {f"c{i}": f"f_c{i}" for i in range(5)})}
U_LEGS = [((1, 2.5), (1, 1)), ((1, 1), (3, 1)), ((3, 2.5), (3, 1))]


def u_sketch(*extra, **flags):
    """c0, c1 and c2 make a U, in cm. `extra` lines follow as c3 and c4; `flags` go on the middle line c1."""
    sketch = line_sketch()
    sketch["curves"] = [curve(f"c{i}", "SketchLine", {"start": [*a, 0.0], "end": [*b, 0.0]})
                        for i, (a, b) in enumerate(U_LEGS + list(extra))]
    sketch["curves"][1].update(flags)
    return sketch


def u_split(make_bundle, sketch, cid="c0", extended=False, refs=U_REFS):
    feature = split([body_pick("t1", "Body1", "bodies"), curve_tool(cid)], extended=extended)
    ctx = context(make_bundle, feature, bodies=bodymap("t1"), sketch=sketch, sketch_refs=refs)
    return one_step(ctx, "SplitBody", "solid.split_body")


@pytest.mark.parametrize("cid", ["c0", "c1", "c2"])
def test_the_curves_joined_to_the_tool_cut_with_it(make_bundle, cid):
    """Fusion cuts along the whole chain, whichever of its curves is picked."""
    p = u_split(make_bundle, u_sketch(), cid)
    assert p["curves"] in (["f_c0", "f_c1", "f_c2"], ["f_c2", "f_c1", "f_c0"])
    assert p["extend"] is False and "line" not in p


def test_a_chain_with_an_extended_tool_is_not_the_plane_of_one_line(make_bundle):
    p = u_split(make_bundle, u_sketch(), "c1", extended=True)
    assert len(p["curves"]) == 3 and "plane" not in p and "extend" not in p


def test_a_construction_curve_is_part_of_the_chain(make_bundle):
    assert len(u_split(make_bundle, u_sketch(construction=True))["curves"]) == 3


def test_a_projected_curve_is_not_part_of_the_chain(make_bundle):
    assert u_split(make_bundle, u_sketch(reference=True))["line"] == "f_c0"


@pytest.mark.parametrize("cid", ["c0", "c2"])
def test_a_branch_ends_the_chain(make_bundle, cid):
    """A third curve at the corner of c0 and c1 stops the chain there, from both sides."""
    p = u_split(make_bundle, u_sketch(((1, 1), (-0.5, 1))), cid)
    assert p.get("line") == "f_c0" if cid == "c0" else p["curves"] in (["f_c1", "f_c2"], ["f_c2", "f_c1"])


def test_a_closed_chain_lists_each_curve_once(make_bundle):
    p = u_split(make_bundle, u_sketch(((1, 2.5), (3, 2.5))))
    assert sorted(p["curves"]) == ["f_c0", "f_c1", "f_c2", "f_c3"]


def test_a_chain_curve_without_a_solidcraft_id_falls_back(make_bundle):
    refs = {0: (7, {"c0": "f_c0"})}
    with pytest.raises(NotMapped, match="did not build"):
        u_split(make_bundle, u_sketch(), refs=refs)
