"""The Split Face mapper."""
import pytest

from face_tools_support import FUSION, body_pick, context, face_pick, faces_of, plane_pick, split_record
from fusion2solidcraft.context import NotMapped
from mapper_support import against, steps_of


def test_record_matches_the_schema():
    assert against(split_record([plane_pick("tool")])["properties"], "split_face_properties") == []


def split_context(make_bundle, record, fusion_faces, sc_faces):
    """A context whose Fusion result has the faces `fusion_faces`, and whose SolidCraft body has `sc_faces` once the
    split ran."""
    ctx = context(make_bundle, record)
    ctx.session.step_bodies[FUSION] = [{}]
    ctx.session.import_names = ["step:fusion"]
    ctx.session.topo["step:fusion"] = faces_of(fusion_faces)

    def split(fake, params):
        fake.topo["Body1"] = faces_of(sc_faces)

    ctx.session.effects["solid.split_face"] = split
    return ctx


def test_split_face_by_a_plane(make_bundle):
    record = split_record([plane_pick("tool")])
    [params] = steps_of(split_context(make_bundle, record, [50, 50], [50, 50]), "SplitFace", ["solid.split_face"])
    assert params == {"name": "SplitFace1", "body": "Body1", "faces": [[20, 5, 5]],
                      "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}}


def test_split_face_that_does_not_give_fusions_faces_falls_back(make_bundle):
    record = split_record([plane_pick("tool")])
    with pytest.raises(NotMapped, match="faces"):
        steps_of(split_context(make_bundle, record, [30, 70], [50, 50]), "SplitFace", [])


def test_split_face_on_the_mirrored_position_falls_back(make_bundle):
    """The two splits have the same face areas, and the faces lie in other places."""
    ctx = split_context(make_bundle, split_record([plane_pick("tool")]), [30, 70], [30, 70])
    ctx.session.topo["step:fusion"] = faces_of([30, 70], centroids=[[3, 5, 10], [13, 5, 10]])

    def split(fake, params):
        fake.topo["Body1"] = faces_of([30, 70], centroids=[[17, 5, 10], [7, 5, 10]])

    ctx.session.effects["solid.split_face"] = split
    with pytest.raises(NotMapped, match="faces"):
        steps_of(ctx, "SplitFace", [])


def test_split_face_by_the_surface_of_a_face(make_bundle):
    record = split_record([face_pick("tool")])
    [params] = steps_of(split_context(make_bundle, record, [1], [1]), "SplitFace", ["solid.split_face"])
    assert params["plane"] == {"origin": [20, 5, 5], "normal": [1, 0, 0]}


AXIS = {"kind": "axis", "role": "direction", "name": "Z", "origin_cm": [0, 0, 0], "direction": [0, 0, 1]}


def sketch_tool(curve_id="l0"):
    return {"kind": "sketch_curve", "role": "tool", "sketch_index": 0, "curve_id": curve_id, "point": [0, 0, 0]}


def test_split_face_along_a_vector_by_one_line_takes_the_plane_of_the_line_and_the_vector(make_bundle):
    record = split_record([sketch_tool()], split_type="AlongVector", extra=[AXIS])
    [params] = steps_of(split_context(make_bundle, record, [1], [1]), "SplitFace", ["solid.split_face"])
    assert params["plane"] == {"origin": [0, 0, 0], "normal": [0, -1, 0]}


def test_split_face_by_all_the_curves_of_a_sketch(make_bundle):
    record = split_record([sketch_tool(c) for c in ("l0", "l1", "l2")], split_type="AlongVector", extra=[AXIS])
    ctx = split_context(make_bundle, record, [1], [1])
    ctx.sketch_refs[0] = (7, {"l0": "c1", "l1": "c2", "l2": "c3"})
    [params] = steps_of(ctx, "SplitFace", ["solid.split_face"])
    assert params["sketch"] == 7 and params["direction"] == [0, 0, 1]
    assert "plane" not in params


@pytest.mark.parametrize("record,match", [
    (split_record([plane_pick("tool")], split_type="ClosestPoint"), "closest point"),
    (split_record([body_pick("tool")]), "body"),
    (split_record([]), "tool"),
])
def test_split_face_options_that_fall_back(make_bundle, record, match):
    with pytest.raises(NotMapped, match=match):
        steps_of(split_context(make_bundle, record, [1], [1]), "SplitFace", [])


def test_split_face_by_some_curves_of_a_sketch_falls_back(make_bundle):
    record = split_record([sketch_tool("l0"), sketch_tool("l1")])
    ctx = split_context(make_bundle, record, [1], [1])
    ctx.sketch_refs[0] = (7, {"l0": "c1", "l1": "c2"})
    with pytest.raises(NotMapped, match="all the curves"):
        steps_of(ctx, "SplitFace", [])
