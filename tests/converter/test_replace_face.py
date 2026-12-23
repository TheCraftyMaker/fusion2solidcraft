"""The Replace Face mapper."""
import pytest

from face_tools_support import FUSION, body_pick, context, faces_of, replace_record
from fusion2solidcraft.context import NotMapped
from mapper_support import against, steps_of


def test_record_matches_the_schema():
    assert against(replace_record()["properties"], "replace_face_properties") == []


def replace_context(make_bundle, record, result_faces):
    ctx = context(make_bundle, record)
    ctx.session.step_bodies[FUSION] = [{}]
    ctx.session.import_names = ["step:fusion"]
    ctx.session.topo["step:fusion"] = faces_of([1], normals=result_faces)
    return ctx


def test_replace_face_takes_the_planar_faces_that_fusion_no_longer_has(make_bundle):
    # The result has every plane of the 20 x 10 x 10 box except the top, which moved to z = 15.
    result = [((0, 0, -1), (0, 0, 0)), ((0, 0, 1), (0, 0, 15)), ((-1, 0, 0), (0, 0, 0)), ((1, 0, 0), (20, 0, 0)),
              ((0, -1, 0), (0, 0, 0)), ((0, 1, 0), (0, 10, 0))]
    record = replace_record(origin_cm=[0, 0, 1.5])
    [params] = steps_of(replace_context(make_bundle, record, result), "ReplaceFace", ["solid.replace_face"])
    assert params == {"name": "ReplaceFace1", "body": "Body1", "faces": [[10, 5, 10]],
                      "target": {"origin": [0, 0, 15], "normal": [0, 0, 1]}}


def test_replace_face_with_no_missing_face_falls_back(make_bundle):
    ctx = replace_context(make_bundle, replace_record(), [((0, 0, -1), (0, 0, 0)), ((0, 0, 1), (0, 0, 10)),
                                                          ((-1, 0, 0), (0, 0, 0)), ((1, 0, 0), (20, 0, 0)),
                                                          ((0, -1, 0), (0, 0, 0)), ((0, 1, 0), (0, 10, 0))])
    with pytest.raises(NotMapped, match="source faces"):
        steps_of(ctx, "ReplaceFace", [])


def test_replace_face_with_a_surface_target_falls_back(make_bundle):
    record = replace_record(picks=[body_pick("target")])
    with pytest.raises(NotMapped, match="target"):
        steps_of(replace_context(make_bundle, record, []), "ReplaceFace", [])
